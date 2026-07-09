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
    missing_flags = [
        "missing_price_flag",
        "bad_ohlc_flag",
        "zero_volume_flag",
        "incomplete_symbol_day_flag",
        "partial_market_day_flag",
        "stale_close_flag",
        "shares_outstanding_missing_flag",
    ]
    missing_flag_summary = panel[missing_flags].sum().rename("rows").to_frame()
    missing_flag_summary["pct_rows"] = missing_flag_summary["rows"] / len(panel)

    key_cols = [
        "raw_open",
        "raw_high",
        "raw_low",
        "raw_close",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "shares_outstanding",
        "market_cap",
        "dollar_volume",
        "ret_1d_clean",
        "fwd_ret_1d_clean",
        "adv_20d",
        "adv_60d",
        "vol_20d",
        "vol_60d",
    ]
    missing_values = panel[key_cols].isna().sum().rename("missing_rows").to_frame()
    missing_values["pct_rows"] = missing_values["missing_rows"] / len(panel)

    outlier_flags = [
        "split_event_flag",
        "extreme_raw_return_flag",
        "extreme_return_flag",
    ]
    outlier_summary = panel[outlier_flags].sum().rename("rows").to_frame()
    outlier_summary["pct_rows"] = outlier_summary["rows"] / len(panel)
    outlier_summary.loc["unclean_return_rows", "rows"] = int((~panel["clean_return_flag"]).sum())
    outlier_summary.loc["unclean_return_rows", "pct_rows"] = float((~panel["clean_return_flag"]).mean())

    returns = panel["ret_1d_clean"].dropna()
    return_summary = returns.describe(percentiles=[0.001, 0.005, 0.01, 0.05, 0.5, 0.95, 0.99, 0.995, 0.999]).to_frame(
        "ret_1d_clean"
    )
    raw_returns = panel["raw_ret_1d"].dropna()
    return_summary["raw_ret_1d"] = raw_returns.describe(
        percentiles=[0.001, 0.005, 0.01, 0.05, 0.5, 0.95, 0.99, 0.995, 0.999]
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

    coverage = pd.DataFrame(
        {
            "value": {
                "raw_hourly_rows": diagnostics["raw_hourly_rows"],
                "daily_panel_rows": diagnostics["daily_rows"],
                "symbols": diagnostics["symbols"],
                "dates": diagnostics["dates"],
                "date_min": diagnostics["date_min"],
                "date_max": diagnostics["date_max"],
            }
        }
    )

    return "\n".join(
        [
            "# Session 1 Validation Report",
            "",
            "## Missing Data",
            "",
            "Coverage of the cleaned daily panel:",
            "",
            write_markdown_table(coverage),
            "",
            "Missing and data-quality flags. `incomplete_symbol_day_flag` means a ticker had fewer regular-session hourly bars than the date's maximum bar count. `partial_market_day_flag` marks early-close or otherwise short market days.",
            "",
            write_markdown_table(missing_flag_summary),
            "",
            "Missing values in key final-panel fields. Return, ADV, and volatility fields are expected to have startup-window NaNs and NaNs where a row was excluded by cleaning flags.",
            "",
            write_markdown_table(missing_values),
            "",
            "## Outliers",
            "",
            "Outlier and corporate-action-related counts. Split-like events are detected from close-to-close ratios near common split or reverse-split ratios. Remaining extreme returns are flagged and excluded from `ret_1d_clean` rather than silently overwritten.",
            "",
            write_markdown_table(outlier_summary),
            "",
            "Largest remaining absolute adjusted returns before the clean-return filter is applied:",
            "",
            write_markdown_table(outliers, index=False),
            "",
            "## Return Distribution",
            "",
            "Distribution of `ret_1d_clean` compared with raw close-to-close returns. The clean series excludes incomplete rows, bad OHLC rows, zero-volume rows, and returns beyond the configured extreme-return threshold.",
            "",
            write_markdown_table(return_summary),
            "",
            "Figure: `reports/session1_return_distribution.png`",
            "",
            "## Toy Strategy Output",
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
