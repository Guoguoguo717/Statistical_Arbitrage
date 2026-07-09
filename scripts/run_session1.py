from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.backtester import BacktestConfig, run_backtest, signal_to_equal_weight_long_short
from src.data_cleaning import CleaningConfig, build_clean_panel


PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"


def _format_cell(value: object) -> str:
    if pd.isna(value):
        return ""
    if isinstance(value, float):
        return f"{value:.6g}"
    text = str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def write_markdown_table(df: pd.DataFrame, index: bool = True) -> str:
    table = df.copy()
    if index:
        table = table.reset_index()
    headers = [str(col) for col in table.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in table.iterrows():
        lines.append("| " + " | ".join(_format_cell(row[col]) for col in table.columns) + " |")
    return "\n".join(lines)


def plot_outputs(panel: pd.DataFrame, daily_bt: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid")

    fig, ax = plt.subplots(figsize=(9, 5))
    panel["ret_1d_clean"].dropna().clip(-0.2, 0.2).hist(bins=100, ax=ax)
    ax.set_title("Clean Daily Return Distribution (Clipped to +/-20%)")
    ax.set_xlabel("Daily return")
    ax.set_ylabel("Count")
    fig.tight_layout()
    fig.savefig(REPORTS / "session1_return_distribution.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    daily_bt["cum_net_return"].plot(ax=ax)
    ax.set_title("Toy Equal-Weight Long-Short Net Equity Curve")
    ax.set_xlabel("PnL date")
    ax.set_ylabel("Cumulative return")
    fig.tight_layout()
    fig.savefig(REPORTS / "session1_toy_equity_curve.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    daily_bt[["gross_exposure", "net_exposure"]].plot(ax=ax)
    ax.set_title("Toy Strategy Exposure")
    ax.set_xlabel("PnL date")
    ax.set_ylabel("Exposure")
    fig.tight_layout()
    fig.savefig(REPORTS / "session1_toy_exposure.png", dpi=150)
    plt.close(fig)


def build_validation_report(
    panel: pd.DataFrame,
    diagnostics: dict[str, object],
    daily_bt: pd.DataFrame,
    bt_summary: dict[str, float],
) -> str:
    flags = [
        "missing_price_flag",
        "bad_ohlc_flag",
        "zero_volume_flag",
        "incomplete_symbol_day_flag",
        "partial_market_day_flag",
        "stale_close_flag",
        "split_event_flag",
        "extreme_raw_return_flag",
        "extreme_return_flag",
        "shares_outstanding_missing_flag",
    ]
    flag_summary = panel[flags].sum().rename("rows").to_frame()
    flag_summary["pct_rows"] = flag_summary["rows"] / len(panel)

    returns = panel["ret_1d_clean"].dropna()
    return_summary = returns.describe(percentiles=[0.001, 0.005, 0.01, 0.05, 0.5, 0.95, 0.99, 0.995, 0.999]).to_frame(
        "ret_1d_clean"
    )

    outliers = (
        panel.reset_index()
        .sort_values("ret_1d", key=lambda s: s.abs(), ascending=False)
        .loc[
            :,
            [
                "date",
                "symbol",
                "raw_close",
                "close",
                "raw_ret_1d",
                "ret_1d",
                "detected_split_factor",
                "split_event_flag",
                "extreme_return_flag",
            ],
        ]
        .head(20)
    )

    sector_counts = (
        panel.reset_index()[["symbol", "gics_sector"]]
        .drop_duplicates()
        .value_counts("gics_sector")
        .rename("tickers")
        .to_frame()
    )

    bt_summary_df = pd.Series(bt_summary, name="value").to_frame()
    bt_head = daily_bt[
        [
            "signal_date",
            "execution_date",
            "gross_return",
            "net_return",
            "turnover",
            "gross_exposure",
            "net_exposure",
            "drawdown",
        ]
    ].head(10)

    diagnostics_df = pd.Series(diagnostics, name="value").to_frame()

    return "\n".join(
        [
            "# Session 1 Validation Report",
            "",
            "## Scope",
            "",
            "Built a daily equity panel from the provided 1-hour OHLCV data, attached sector and shares-outstanding data, constructed daily returns/forward returns/liquidity/volatility fields, and tested a transparent target-weight backtester with a dummy equal-weight long-short signal.",
            "",
            "The raw OHLCV files contain pre-market and after-hours bars. The daily panel uses America/New_York regular-session hourly bars with hours 09:00 through 15:00. For early-close days, the expected bar count is date-specific; a ticker is marked incomplete only when it has fewer bars than the date's maximum.",
            "",
            "Split-like price jumps are detected from close-to-close ratios near common split/reverse-split ratios. Raw prices are preserved; adjusted OHLC fields are used for returns. Market capitalization and dollar volume use raw close because shares outstanding are actual historical shares.",
            "",
            "## Dataset Diagnostics",
            "",
            write_markdown_table(diagnostics_df),
            "",
            "## Data Quality Flags",
            "",
            write_markdown_table(flag_summary),
            "",
            "## Sector Coverage",
            "",
            write_markdown_table(sector_counts),
            "",
            "## Clean Return Distribution",
            "",
            write_markdown_table(return_summary),
            "",
            "Figure: `reports/session1_return_distribution.png`",
            "",
            "## Largest Remaining Absolute Returns",
            "",
            write_markdown_table(outliers, index=False),
            "",
            "## Toy Strategy",
            "",
            "Dummy signal: one-day reversal score `-ret_1d_clean`, constructed on signal date t and applied to forward return t+1. The highest 20% scores are long and the lowest 20% are short, with gross exposure near 1.0 and net exposure near 0. Transaction cost placeholder is set to 1 bp per unit turnover.",
            "",
            "### Backtest Summary",
            "",
            write_markdown_table(bt_summary_df),
            "",
            "### First Backtest Rows",
            "",
            write_markdown_table(bt_head, index=True),
            "",
            "Figures: `reports/session1_toy_equity_curve.png`, `reports/session1_toy_exposure.png`",
            "",
            "## Known Limitations",
            "",
            "- The split adjustment is rule-based. Remaining extreme returns are flagged rather than silently deleted.",
            "- The supplied data appears survivorship-biased because it is a current S&P 500-style constituent list over historical dates.",
            "- Transaction costs are a placeholder only; realistic cost modeling is reserved for a later session.",
            "- The toy strategy is for infrastructure validation, not alpha evidence.",
            "",
        ]
    )


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)

    panel, diagnostics = build_clean_panel(CleaningConfig(raw_dir=ROOT / "data" / "raw"))
    panel_path = PROCESSED / "clean_daily_panel.parquet"
    panel.to_parquet(panel_path)

    score = -panel["ret_1d_clean"]
    tradable = (
        panel["clean_return_flag"]
        & panel["fwd_ret_1d_clean"].notna()
        & panel["adv_20d"].notna()
        & panel["vol_20d"].notna()
    )
    bt_config = BacktestConfig(gross_target=1.0, long_quantile=0.2, short_quantile=0.2, cost_bps=1.0)
    weights = signal_to_equal_weight_long_short(score, tradable=tradable, config=bt_config)
    weights.to_frame().to_parquet(PROCESSED / "toy_equal_weight_long_short_weights.parquet")

    daily_bt, weight_detail, bt_summary = run_backtest(
        panel,
        weights,
        return_col="fwd_ret_1d_clean",
        cost_bps=bt_config.cost_bps,
    )
    daily_bt.to_csv(PROCESSED / "toy_strategy_daily_returns.csv", index=False)
    weight_detail.to_parquet(PROCESSED / "toy_strategy_weight_detail.parquet")
    (PROCESSED / "session1_diagnostics.json").write_text(json.dumps(diagnostics, indent=2), encoding="utf-8")
    (PROCESSED / "toy_strategy_summary.json").write_text(json.dumps(bt_summary, indent=2), encoding="utf-8")

    plot_outputs(panel, daily_bt)
    report = build_validation_report(panel, diagnostics, daily_bt, bt_summary)
    (REPORTS / "session1_validation_report.md").write_text(report, encoding="utf-8")

    print(f"clean panel: {panel_path}")
    print(f"validation report: {REPORTS / 'session1_validation_report.md'}")
    print(json.dumps(bt_summary, indent=2))


if __name__ == "__main__":
    main()
