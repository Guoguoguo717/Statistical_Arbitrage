# Statistical_Arbitrage

Statistical arbitrage research project.

Session 1 builds the data foundation and a transparent backtester:

- clean daily equity panel from provided hourly OHLCV data;
- sector and shares-outstanding joins;
- daily returns, forward returns, ADV, volatility, and quality flags;
- target-weight long-short backtester with turnover, cost placeholder, exposure, PnL, Sharpe, and drawdown;
- validation report for data quality and a toy equal-weight long-short strategy.

Run Session 1:

```bash
./.conda/bin/python scripts/run_session1.py
```

