# Maintenance Log

## 2026-07-09

### Project understanding / Context
项目是一个 10-session 的股票统计套利研究流程。当前只完成 Session 1：从原始 1 小时 OHLCV、S&P 500 metadata、shares outstanding 数据构建日频 clean panel，并实现透明的 target-weight 回测器。

原始 OHLCV 数据包含盘前和盘后小时 bar。Session 1 日频聚合使用 America/New_York 时区下 09:00 到 15:00 的常规交易小时 bar。早收盘日按当日最大 bar 数处理；单个 ticker 少于当日最大 bar 数时标记为 incomplete。

### Changes planned
- 创建项目专用 Python 环境，避免依赖当前 base 环境中缺失的 pandas/pyarrow。
- 新增数据清洗模块，生成以 date 和 symbol 为索引的日频 clean panel。
- 新增 backtester 模块，明确 signal date、execution date 和 PnL date，避免 look-ahead。
- 新增 Session 1 运行脚本和验证报告产物。

### Changes made
- 创建项目环境：`.conda/`，依赖记录在 `environment.yml`。
- 新增 `src/data_cleaning.py`：
  - 读取 `data/raw/ohlcv_1h_all.parquet`、`sp500_tickers.csv`、`shares_outstanding.csv`、`shares_outstanding_history.parquet`。
  - 将小时 OHLCV 聚合为日频 OHLCV。
  - 保留 raw OHLC，同时生成 split-like adjustment 后的 OHLC 用于收益。
  - 用 raw close 计算 dollar volume 和 market cap，避免 adjusted price 乘实际历史 shares 造成市值失真。
  - 构造 `ret_1d`、`fwd_ret_1d`、`fwd_ret_5d`、`adv_20d`、`adv_60d`、`vol_20d`、`vol_60d` 和质量 flags。
- 新增 `src/backtester.py`：
  - 支持 signal score 转 equal-weight long-short weights。
  - 支持 target weights 回测、turnover、transaction cost placeholder、gross/net returns、drawdown、gross/net exposure。
  - 权重在 signal date t 构造，PnL 使用下一交易日 t+1 的 forward return。
- 新增 `scripts/run_session1.py`：
  - 一键生成 clean panel、toy weights、toy strategy daily returns、summary JSON、图表和 validation report。
- 新增 `.gitignore`，排除 `.conda/`、`__pycache__/`、`.DS_Store` 和 Python bytecode。

### Validation
- 创建环境成功：
  - Python 3.11.15
  - pandas 3.0.3
  - pyarrow 23.0.1
  - numpy 2.4.6
- 运行 `./.conda/bin/python scripts/run_session1.py` 成功。
- 运行 `./.conda/bin/python -m py_compile src/data_cleaning.py src/backtester.py scripts/run_session1.py` 成功。
- 生成主要产物：
  - `data/processed/clean_daily_panel.parquet`
  - `data/processed/toy_equal_weight_long_short_weights.parquet`
  - `data/processed/toy_strategy_daily_returns.csv`
  - `data/processed/toy_strategy_weight_detail.parquet`
  - `reports/session1_validation_report.md`
  - `reports/session1_return_distribution.png`
  - `reports/session1_toy_equity_curve.png`
  - `reports/session1_toy_exposure.png`
- Clean panel 验证：
  - 403,015 行
  - 503 个 ticker
  - 817 个交易日期
  - 日期范围 2023-03-28 到 2026-06-30
  - 0 个 missing price days
  - 0 个 zero volume days
  - 0 个 bad OHLC days
  - 4,297 个 incomplete symbol days
  - 26 个 split-like events
  - 176 个 adjusted 后仍极端的收益行
- Toy strategy 验证：
  - 800 个回测 PnL 日
  - gross exposure 平均 1.0
  - net exposure 平均 0.0
  - 1 bp turnover cost placeholder 后 Sharpe 约 0.506
  - 最大回撤约 -10.97%

### Issues found
- 原始价格并非完全 adjusted price，存在明显 split/corporate-action-like 跳变。当前使用规则式 split ratio 检测和价格调整，剩余极端收益只标记，不静默删除。
- 数据使用当前 S&P 500 风格成分股清单回看历史，存在 survivorship bias。Session 1 先记录风险，后续 universe selection 需要明确处理。
- Transaction cost 目前只是 turnover bps placeholder，真实 cost model 留到后续 session。
- Toy strategy 仅用于基础设施验证，不代表 alpha 结论。

### Next steps
- Session 2 可基于 `clean_daily_panel.parquet` 做 universe selection 和 PCA。
- 在 PCA 前应决定极端收益行的处理口径：直接过滤、winsorize、或按 ticker/date 进一步人工复核 corporate actions。

### Follow-up report revision
- 按 Session 1 homework 要求收窄 `reports/session1_validation_report.md`，只保留四个提交重点：
  - missing data
  - outliers
  - return distribution
  - toy strategy output
- 修改 `scripts/run_session1.py` 的报告生成逻辑，避免下次重跑时恢复旧版报告结构。
- 重新运行 `./.conda/bin/python scripts/run_session1.py` 成功。
- 重新运行 `./.conda/bin/python -m py_compile scripts/run_session1.py src/data_cleaning.py src/backtester.py` 成功。
