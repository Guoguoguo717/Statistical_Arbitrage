# Session 1 Validation Report

## Missing Data

Coverage of the cleaned daily panel:

| index | value |
| --- | --- |
| raw_hourly_rows | 3138469 |
| daily_panel_rows | 403015 |
| symbols | 503 |
| dates | 817 |
| date_min | 2023-03-28 |
| date_max | 2026-06-30 |

Missing and data-quality flags. `incomplete_symbol_day_flag` means a ticker had fewer regular-session hourly bars than the date's maximum bar count. `partial_market_day_flag` marks early-close or otherwise short market days.

| index | rows | pct_rows |
| --- | --- | --- |
| missing_price_flag | 0 | 0 |
| bad_ohlc_flag | 0 | 0 |
| zero_volume_flag | 0 | 0 |
| incomplete_symbol_day_flag | 4297 | 0.0106621 |
| partial_market_day_flag | 2454 | 0.0060891 |
| stale_close_flag | 0 | 0 |
| shares_outstanding_missing_flag | 0 | 0 |

Missing values in key final-panel fields. Return, ADV, and volatility fields are expected to have startup-window NaNs and NaNs where a row was excluded by cleaning flags.

| index | missing_rows | pct_rows |
| --- | --- | --- |
| raw_open | 0 | 0 |
| raw_high | 0 | 0 |
| raw_low | 0 | 0 |
| raw_close | 0 | 0 |
| open | 0 | 0 |
| high | 0 | 0 |
| low | 0 | 0 |
| close | 0 | 0 |
| volume | 0 | 0 |
| shares_outstanding | 0 | 0 |
| market_cap | 0 | 0 |
| dollar_volume | 0 | 0 |
| ret_1d_clean | 4974 | 0.012342 |
| fwd_ret_1d_clean | 4974 | 0.012342 |
| adv_20d | 4516 | 0.0112055 |
| adv_60d | 14528 | 0.0360483 |
| vol_20d | 5017 | 0.0124487 |
| vol_60d | 15028 | 0.0372889 |

## Outliers

Outlier and corporate-action-related counts. Split-like events are detected from close-to-close ratios near common split or reverse-split ratios. Remaining extreme returns are flagged and excluded from `ret_1d_clean` rather than silently overwritten.

| index | rows | pct_rows |
| --- | --- | --- |
| split_event_flag | 26 | 6.45137e-05 |
| extreme_raw_return_flag | 202 | 0.000501222 |
| extreme_return_flag | 176 | 0.000436708 |
| unclean_return_rows | 4473 | 0.0110988 |

Largest remaining absolute adjusted returns before the clean-return filter is applied:

| date | symbol | raw_close | close | raw_ret_1d | ret_1d | detected_split_factor | split_event_flag | extreme_return_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-05-21 00:00:00 | BNY | 139.015 | 139.015 | 12.6089 | 12.6089 | 1 | False | True |
| 2024-06-26 00:00:00 | CMG | 65.86 | 65.86 | -0.979939 | -0.979939 | 1 | False | True |
| 2026-04-06 00:00:00 | BKNG | 176.2 | 176.2 | -0.957977 | -0.957977 | 1 | False | True |
| 2026-06-12 00:00:00 | KLAC | 254.65 | 254.65 | -0.894364 | -0.894364 | 1 | False | True |
| 2024-09-17 00:00:00 | DECK | 155.43 | 155.43 | -0.834185 | -0.834185 | 1 | False | True |
| 2025-11-03 00:00:00 | DD | 34.73 | 104.19 | -0.574674 | -0.574674 | 1 | False | True |
| 2023-06-08 00:00:00 | CVNA | 24.26 | 4.852 | 0.563144 | 0.563144 | 1 | False | True |
| 2024-04-11 00:00:00 | GL | 49.19 | 49.19 | -0.531077 | -0.531077 | 1 | False | True |
| 2024-03-04 00:00:00 | DOC | 16.85 | 16.85 | 0.497778 | 0.497778 | 1 | False | True |
| 2024-11-07 00:00:00 | APP | 246.27 | 246.27 | 0.461109 | 0.461109 | 1 | False | True |
| 2025-11-11 00:00:00 | FISV | 64.25 | 64.25 | -0.437686 | -0.437686 | 1 | False | True |
| 2024-07-26 00:00:00 | DXCM | 63.96 | 63.96 | -0.407449 | -0.407449 | 1 | False | True |
| 2023-07-19 00:00:00 | CVNA | 55.91 | 11.182 | 0.40548 | 0.40548 | 1 | False | True |
| 2025-07-02 00:00:00 | CNC | 33.8 | 33.8 | -0.403249 | -0.403249 | 1 | False | True |
| 2026-05-06 00:00:00 | FLEX | 134.8 | 134.8 | 0.399066 | 0.399066 | 1 | False | True |
| 2025-08-08 00:00:00 | TTD | 54.27 | 54.27 | -0.385878 | -0.385878 | 1 | False | True |
| 2025-02-13 00:00:00 | WST | 198.23 | 198.23 | -0.385419 | -0.385419 | 1 | False | True |
| 2025-07-31 00:00:00 | ALGN | 129.06 | 129.06 | -0.366639 | -0.366639 | 1 | False | True |
| 2025-08-13 00:00:00 | PSKY | 15 | 15 | 0.36612 | 0.36612 | 1 | False | True |
| 2024-01-19 00:00:00 | SMCI | 423.79 | 42.379 | 0.360831 | 0.360831 | 1 | False | True |

## Return Distribution

Distribution of `ret_1d_clean` compared with raw close-to-close returns. The clean series excludes incomplete rows, bad OHLC rows, zero-volume rows, and returns beyond the configured extreme-return threshold.

| index | ret_1d_clean | raw_ret_1d |
| --- | --- | --- |
| count | 398041 | 402512 |
| mean | 0.000693739 | 0.000734857 |
| std | 0.0203179 | 0.0303954 |
| min | -0.19991 | -0.979939 |
| 0.1% | -0.116096 | -0.125355 |
| 0.5% | -0.0728405 | -0.0737143 |
| 1% | -0.0564302 | -0.0567095 |
| 5% | -0.0285883 | -0.0285056 |
| 50% | 0.000692361 | 0.000738641 |
| 95% | 0.0297351 | 0.0296828 |
| 99% | 0.0584371 | 0.0588024 |
| 99.5% | 0.0754255 | 0.0764507 |
| 99.9% | 0.12715 | 0.138519 |
| max | 0.199411 | 12.6089 |

Figure: `reports/session1_return_distribution.png`

## Toy Strategy Output

Dummy signal: one-day reversal score `-ret_1d_clean`, constructed on signal date t and applied to forward return t+1. The highest 20% scores are long and the lowest 20% are short, with gross exposure near 1.0 and net exposure near 0. Transaction cost placeholder is set to 1 bp per unit turnover.

### Backtest Summary

| index | value |
| --- | --- |
| days | 800 |
| total_net_return | 0.124515 |
| annualized_net_return | 0.0376575 |
| annualized_net_vol | 0.0792568 |
| sharpe | 0.505896 |
| gross_sharpe | 1.00374 |
| max_drawdown | -0.109714 |
| avg_turnover | 1.56568 |
| avg_gross_exposure | 1 |
| avg_net_exposure | 0 |
| hit_rate | 0.4925 |
| total_transaction_cost | 0.125254 |

### First Backtest Rows

| pnl_date | signal_date | execution_date | gross_return | net_return | turnover | gross_exposure | net_exposure | drawdown |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023-04-13 00:00:00 | 2023-04-12 00:00:00 | 2023-04-13 00:00:00 | 0.00256505 | 0.00246505 | 1 | 1 | 0 | 0 |
| 2023-04-14 00:00:00 | 2023-04-13 00:00:00 | 2023-04-14 00:00:00 | -0.00128401 | -0.00145484 | 1.70833 | 1 | 0 | -0.00145484 |
| 2023-04-17 00:00:00 | 2023-04-14 00:00:00 | 2023-04-17 00:00:00 | 0.00278771 | 0.00264709 | 1.40625 | 1 | 0 | 0 |
| 2023-04-18 00:00:00 | 2023-04-17 00:00:00 | 2023-04-18 00:00:00 | -0.000900082 | -0.00106467 | 1.64583 | 1 | 0 | -0.00106467 |
| 2023-04-19 00:00:00 | 2023-04-18 00:00:00 | 2023-04-19 00:00:00 | 0.000634148 | 0.000478939 | 1.55208 | 1 | 0 | -0.000586236 |
| 2023-04-20 00:00:00 | 2023-04-19 00:00:00 | 2023-04-20 00:00:00 | -0.000393771 | -0.000548979 | 1.55208 | 1 | 0 | -0.00113489 |
| 2023-04-21 00:00:00 | 2023-04-20 00:00:00 | 2023-04-21 00:00:00 | -0.000979228 | -0.00113652 | 1.57292 | 1 | 0 | -0.00227012 |
| 2023-04-24 00:00:00 | 2023-04-21 00:00:00 | 2023-04-24 00:00:00 | -0.000891658 | -0.00104166 | 1.5 | 1 | 0 | -0.00330942 |
| 2023-04-25 00:00:00 | 2023-04-24 00:00:00 | 2023-04-25 00:00:00 | 0.000708703 | 0.000557661 | 1.51042 | 1 | 0 | -0.0027536 |
| 2023-04-26 00:00:00 | 2023-04-25 00:00:00 | 2023-04-26 00:00:00 | 0.00502994 | 0.0048789 | 1.51042 | 1 | 0 | 0 |

Figures: `reports/session1_toy_equity_curve.png`, `reports/session1_toy_exposure.png`
