from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


REGULAR_SESSION_HOURS_ET = tuple(range(9, 16))
SPLIT_RATIO_CANDIDATES = np.array(
    [
        1 / 20,
        1 / 15,
        1 / 12,
        1 / 10,
        1 / 8,
        1 / 5,
        1 / 4,
        1 / 3,
        1 / 2,
        2,
        3,
        4,
        5,
        8,
        10,
        12,
        15,
        20,
    ],
    dtype=float,
)


@dataclass(frozen=True)
class CleaningConfig:
    raw_dir: Path = Path("data/raw")
    regular_hours_et: tuple[int, ...] = REGULAR_SESSION_HOURS_ET
    split_ratio_tolerance: float = 0.035
    split_min_abs_return: float = 0.30
    stale_window: int = 5
    extreme_return_threshold: float = 0.20
    adv_windows: tuple[int, ...] = (20, 60)
    vol_windows: tuple[int, ...] = (20, 60)


def load_raw_inputs(config: CleaningConfig) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    raw_dir = config.raw_dir
    ohlcv = pd.read_parquet(raw_dir / "ohlcv_1h_all.parquet")
    tickers = pd.read_csv(raw_dir / "sp500_tickers.csv")
    shares_static = pd.read_csv(raw_dir / "shares_outstanding.csv")
    shares_history = pd.read_parquet(raw_dir / "shares_outstanding_history.parquet")
    return ohlcv, tickers, shares_static, shares_history


def aggregate_hourly_to_daily(ohlcv: pd.DataFrame, config: CleaningConfig) -> pd.DataFrame:
    df = ohlcv.copy()
    ts_et = df["ts_event"].dt.tz_convert("America/New_York")
    df["date"] = ts_et.dt.normalize().dt.tz_localize(None)
    df["hour_et"] = ts_et.dt.hour
    df = df[df["hour_et"].isin(config.regular_hours_et)].copy()
    df = df.sort_values(["symbol", "date", "ts_event"])

    daily = (
        df.groupby(["date", "symbol"], observed=True)
        .agg(
            raw_open=("open", "first"),
            raw_high=("high", "max"),
            raw_low=("low", "min"),
            raw_close=("close", "last"),
            volume=("volume", "sum"),
            bars_count=("close", "size"),
            first_bar_utc=("ts_event", "first"),
            last_bar_utc=("ts_event", "last"),
        )
        .reset_index()
    )
    date_max_bars = daily.groupby("date")["bars_count"].max().rename("date_max_bars")
    daily = daily.merge(date_max_bars, on="date", how="left")
    daily["partial_market_day_flag"] = daily["date_max_bars"] < len(config.regular_hours_et)
    daily["incomplete_symbol_day_flag"] = daily["bars_count"] < daily["date_max_bars"]
    daily["usable_price_day_flag"] = (daily["date_max_bars"] >= 4) & ~daily["incomplete_symbol_day_flag"]
    return daily.sort_values(["symbol", "date"]).reset_index(drop=True)


def _nearest_split_ratio(price_ratio: pd.Series, config: CleaningConfig) -> pd.Series:
    ratio_values = price_ratio.to_numpy(dtype=float)
    distance = np.abs(np.log(ratio_values[:, None] / SPLIT_RATIO_CANDIDATES[None, :]))
    nearest_idx = np.nanargmin(np.where(np.isfinite(distance), distance, np.inf), axis=1)
    nearest = SPLIT_RATIO_CANDIDATES[nearest_idx]
    nearest_distance = distance[np.arange(len(distance)), nearest_idx]
    raw_return = price_ratio - 1.0
    is_event = (np.abs(raw_return) >= config.split_min_abs_return) & (
        nearest_distance <= config.split_ratio_tolerance
    )
    out = pd.Series(1.0, index=price_ratio.index, dtype=float)
    out.loc[is_event] = nearest[is_event]
    out.loc[~np.isfinite(price_ratio)] = 1.0
    return out


def add_corporate_action_adjusted_prices(daily: pd.DataFrame, config: CleaningConfig) -> pd.DataFrame:
    pieces: list[pd.DataFrame] = []
    price_cols = ["open", "high", "low", "close"]
    raw_price_cols = [f"raw_{col}" for col in price_cols]

    for _, group in daily.sort_values(["symbol", "date"]).groupby("symbol", sort=False):
        g = group.copy()
        price_ratio = g["raw_close"] / g["raw_close"].shift(1)
        g["raw_ret_1d"] = price_ratio - 1.0
        g["detected_split_factor"] = _nearest_split_ratio(price_ratio, config)
        future_factors = g["detected_split_factor"].shift(-1).fillna(1.0)
        g["price_adjustment_factor"] = future_factors.iloc[::-1].cumprod().iloc[::-1].to_numpy()
        for raw_col, clean_col in zip(raw_price_cols, price_cols, strict=True):
            g[clean_col] = g[raw_col] * g["price_adjustment_factor"]
        pieces.append(g)

    out = pd.concat(pieces, ignore_index=True).sort_values(["date", "symbol"])
    out["split_event_flag"] = out["detected_split_factor"].ne(1.0)
    return out.reset_index(drop=True)


def attach_metadata_and_shares(
    daily: pd.DataFrame,
    tickers: pd.DataFrame,
    shares_static: pd.DataFrame,
    shares_history: pd.DataFrame,
) -> pd.DataFrame:
    ticker_cols = [
        "symbol",
        "security",
        "gics_sector",
        "gics_sub_industry",
        "date_added",
        "cik",
        "databento_symbol",
        "yahoo_symbol",
    ]
    panel = daily.merge(tickers[ticker_cols], on="symbol", how="left", validate="many_to_one")

    hist = shares_history.rename(columns={"yahoo_symbol": "symbol"}).copy()
    hist["date"] = hist["date"].dt.tz_convert("America/New_York").dt.normalize().dt.tz_localize(None)
    hist = hist.sort_values(["date", "symbol"])
    left = panel.sort_values(["date", "symbol"])
    panel = pd.merge_asof(
        left,
        hist[["date", "symbol", "shares_outstanding"]].sort_values(["date", "symbol"]),
        by="symbol",
        on="date",
        direction="backward",
        allow_exact_matches=True,
    )

    fallback = shares_static[["symbol", "shares_outstanding", "market_cap", "float_shares"]].rename(
        columns={
            "shares_outstanding": "shares_outstanding_static",
            "market_cap": "market_cap_static",
        }
    )
    panel = panel.merge(fallback, on="symbol", how="left", validate="many_to_one")
    panel["shares_outstanding"] = panel["shares_outstanding"].fillna(panel["shares_outstanding_static"])
    panel["shares_outstanding_missing_flag"] = panel["shares_outstanding"].isna()
    panel["market_cap"] = panel["raw_close"] * panel["shares_outstanding"]
    panel["dollar_volume"] = panel["raw_close"] * panel["volume"]
    return panel


def add_returns_and_features(panel: pd.DataFrame, config: CleaningConfig) -> pd.DataFrame:
    panel = panel.sort_values(["symbol", "date"]).copy()
    grouped = panel.groupby("symbol", sort=False)
    panel["ret_1d"] = grouped["close"].pct_change()
    panel["log_ret_1d"] = grouped["close"].transform(lambda s: np.log(s).diff())
    panel["fwd_ret_1d"] = grouped["ret_1d"].shift(-1)
    panel["fwd_ret_5d"] = grouped["close"].shift(-5) / panel["close"] - 1.0

    for window in config.adv_windows:
        panel[f"adv_{window}d"] = grouped["dollar_volume"].transform(
            lambda s, w=window: s.rolling(w, min_periods=max(5, w // 2)).mean()
        )
    for window in config.vol_windows:
        panel[f"vol_{window}d"] = grouped["ret_1d"].transform(
            lambda s, w=window: s.rolling(w, min_periods=max(5, w // 2)).std() * np.sqrt(252)
        )

    panel["missing_price_flag"] = panel[["open", "high", "low", "close"]].isna().any(axis=1)
    panel["bad_ohlc_flag"] = (
        (panel["high"] < panel[["open", "close", "low"]].max(axis=1))
        | (panel["low"] > panel[["open", "close", "high"]].min(axis=1))
        | (panel[["open", "high", "low", "close"]] <= 0).any(axis=1)
    )
    panel["zero_volume_flag"] = panel["volume"].le(0)
    panel["stale_close_flag"] = grouped["close"].transform(
        lambda s: s.diff().abs().eq(0).rolling(config.stale_window, min_periods=config.stale_window).sum()
        >= config.stale_window
    )
    panel["extreme_raw_return_flag"] = panel["raw_ret_1d"].abs().gt(config.extreme_return_threshold)
    panel["extreme_return_flag"] = panel["ret_1d"].abs().gt(config.extreme_return_threshold)
    panel["clean_return_flag"] = (
        panel["usable_price_day_flag"]
        & ~panel["missing_price_flag"]
        & ~panel["bad_ohlc_flag"]
        & ~panel["zero_volume_flag"]
        & ~panel["extreme_return_flag"]
    )
    panel["ret_1d_clean"] = panel["ret_1d"].where(panel["clean_return_flag"])
    panel["fwd_ret_1d_clean"] = grouped["ret_1d_clean"].shift(-1)
    return panel.sort_values(["date", "symbol"]).reset_index(drop=True)


def build_clean_panel(config: CleaningConfig | None = None) -> tuple[pd.DataFrame, dict[str, object]]:
    config = config or CleaningConfig()
    ohlcv, tickers, shares_static, shares_history = load_raw_inputs(config)
    daily = aggregate_hourly_to_daily(ohlcv, config)
    daily = add_corporate_action_adjusted_prices(daily, config)
    panel = attach_metadata_and_shares(daily, tickers, shares_static, shares_history)
    panel = add_returns_and_features(panel, config)
    panel = panel.set_index(["date", "symbol"]).sort_index()

    diagnostics = {
        "raw_hourly_rows": int(len(ohlcv)),
        "daily_rows": int(len(panel)),
        "symbols": int(panel.index.get_level_values("symbol").nunique()),
        "dates": int(panel.index.get_level_values("date").nunique()),
        "date_min": str(panel.index.get_level_values("date").min().date()),
        "date_max": str(panel.index.get_level_values("date").max().date()),
        "split_events": int(panel["split_event_flag"].sum()),
        "extreme_raw_returns": int(panel["extreme_raw_return_flag"].sum()),
        "extreme_clean_returns": int(panel["extreme_return_flag"].sum()),
        "incomplete_symbol_days": int(panel["incomplete_symbol_day_flag"].sum()),
        "zero_volume_days": int(panel["zero_volume_flag"].sum()),
        "missing_price_days": int(panel["missing_price_flag"].sum()),
        "bad_ohlc_days": int(panel["bad_ohlc_flag"].sum()),
        "stale_close_days": int(panel["stale_close_flag"].sum()),
        "shares_missing_days": int(panel["shares_outstanding_missing_flag"].sum()),
    }
    return panel, diagnostics
