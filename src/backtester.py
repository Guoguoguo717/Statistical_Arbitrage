from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestConfig:
    gross_target: float = 1.0
    long_quantile: float = 0.2
    short_quantile: float = 0.2
    cost_bps: float = 0.0
    min_names_per_side: int = 10


def signal_to_equal_weight_long_short(
    scores: pd.Series,
    tradable: pd.Series | None = None,
    config: BacktestConfig | None = None,
) -> pd.Series:
    config = config or BacktestConfig()
    if not isinstance(scores.index, pd.MultiIndex):
        raise ValueError("scores must be indexed by date and symbol")

    data = scores.rename("score").to_frame()
    if tradable is not None:
        data["tradable"] = tradable.reindex(scores.index).fillna(False).astype(bool)
        data = data[data["tradable"]]
    data = data[np.isfinite(data["score"])]

    weights: list[pd.Series] = []
    for date, group in data.groupby(level=0, sort=True):
        group = group.droplevel(0)
        n = len(group)
        if n < 2 * config.min_names_per_side:
            continue
        long_n = max(config.min_names_per_side, int(np.floor(n * config.long_quantile)))
        short_n = max(config.min_names_per_side, int(np.floor(n * config.short_quantile)))
        if long_n + short_n > n:
            continue
        ranked = group["score"].sort_values()
        short_symbols = ranked.index[:short_n]
        long_symbols = ranked.index[-long_n:]
        w = pd.Series(0.0, index=group.index, name="target_weight")
        w.loc[long_symbols] = (config.gross_target / 2.0) / long_n
        w.loc[short_symbols] = -(config.gross_target / 2.0) / short_n
        w.index = pd.MultiIndex.from_product([[date], w.index], names=scores.index.names)
        weights.append(w)

    if not weights:
        return pd.Series(dtype=float, name="target_weight", index=scores.index[:0])
    return pd.concat(weights).sort_index().rename("target_weight")


def run_backtest(
    panel: pd.DataFrame,
    target_weights: pd.Series,
    return_col: str = "fwd_ret_1d_clean",
    cost_bps: float = 0.0,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    if not isinstance(panel.index, pd.MultiIndex):
        raise ValueError("panel must be indexed by date and symbol")
    if not isinstance(target_weights.index, pd.MultiIndex):
        raise ValueError("target_weights must be indexed by date and symbol")

    dates = panel.index.get_level_values("date").unique().sort_values()
    next_date = pd.Series(dates[1:], index=dates[:-1], name="pnl_date")

    weights = target_weights.rename("target_weight").dropna().sort_index()
    weights = weights[weights.index.get_level_values("date").isin(next_date.index)]
    signal_dates = weights.index.get_level_values("date").unique().sort_values()
    data = panel[[return_col]].join(weights, how="left")
    data["target_weight"] = data["target_weight"].fillna(0.0)
    data = data[data.index.get_level_values("date").isin(signal_dates)].copy()
    data["weighted_return"] = data["target_weight"] * data[return_col].fillna(0.0)
    data["long_contribution"] = data["weighted_return"].where(data["target_weight"] > 0, 0.0)
    data["short_contribution"] = data["weighted_return"].where(data["target_weight"] < 0, 0.0)

    by_date = data.groupby(level=0, sort=True)
    daily = pd.DataFrame(
        {
            "gross_return": by_date["weighted_return"].sum(),
            "long_contribution": by_date["long_contribution"].sum(),
            "short_contribution": by_date["short_contribution"].sum(),
            "gross_exposure": by_date["target_weight"].apply(lambda s: s.abs().sum()),
            "net_exposure": by_date["target_weight"].sum(),
            "long_exposure": by_date["target_weight"].apply(lambda s: s[s > 0].sum()),
            "short_exposure": by_date["target_weight"].apply(lambda s: s[s < 0].sum()),
        }
    )

    wide_weights = data["target_weight"].unstack("symbol").fillna(0.0)
    turnover = wide_weights.diff().abs().sum(axis=1)
    if len(turnover):
        turnover.iloc[0] = wide_weights.iloc[0].abs().sum()
    daily["turnover"] = turnover
    daily["transaction_cost"] = daily["turnover"] * cost_bps / 10_000.0
    daily["net_return"] = daily["gross_return"] - daily["transaction_cost"]
    daily["cum_gross_return"] = (1.0 + daily["gross_return"]).cumprod() - 1.0
    daily["cum_net_return"] = (1.0 + daily["net_return"]).cumprod() - 1.0
    wealth = 1.0 + daily["cum_net_return"]
    daily["drawdown"] = wealth / wealth.cummax() - 1.0
    daily["signal_date"] = daily.index
    daily["pnl_date"] = daily.index.map(next_date)
    daily["execution_date"] = daily["pnl_date"]
    daily = daily.set_index("pnl_date", drop=False)

    weight_detail = data[["target_weight", return_col, "weighted_return"]].copy()
    summary = summarize_backtest(daily)
    return daily, weight_detail, summary


def summarize_backtest(daily: pd.DataFrame) -> dict[str, float]:
    ret = daily["net_return"].dropna()
    gross_ret = daily["gross_return"].dropna()
    ann_factor = 252.0
    vol = ret.std(ddof=1)
    gross_vol = gross_ret.std(ddof=1)
    summary = {
        "days": float(len(ret)),
        "total_net_return": float((1.0 + ret).prod() - 1.0) if len(ret) else np.nan,
        "annualized_net_return": float((1.0 + ret).prod() ** (ann_factor / len(ret)) - 1.0)
        if len(ret)
        else np.nan,
        "annualized_net_vol": float(vol * np.sqrt(ann_factor)) if len(ret) else np.nan,
        "sharpe": float(ret.mean() / vol * np.sqrt(ann_factor)) if len(ret) > 1 and vol > 0 else np.nan,
        "gross_sharpe": float(gross_ret.mean() / gross_vol * np.sqrt(ann_factor))
        if len(gross_ret) > 1 and gross_vol > 0
        else np.nan,
        "max_drawdown": float(daily["drawdown"].min()) if len(daily) else np.nan,
        "avg_turnover": float(daily["turnover"].mean()) if len(daily) else np.nan,
        "avg_gross_exposure": float(daily["gross_exposure"].mean()) if len(daily) else np.nan,
        "avg_net_exposure": float(daily["net_exposure"].mean()) if len(daily) else np.nan,
        "hit_rate": float((ret > 0).mean()) if len(ret) else np.nan,
        "total_transaction_cost": float(daily["transaction_cost"].sum()) if len(daily) else np.nan,
    }
    return summary
