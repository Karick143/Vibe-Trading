# Long-only research | December 23, 2026

Keep the weekly SMH/GLD paper test unchanged. Retain capped_earnings as a research candidate. Adding earnings to plain momentum improved the final balance by only $9 at baseline costs and lost that advantage at 20 bp. Breakouts and the combined model underperformed simpler momentum. The cash rule cut month-end drawdown at the expense of return. A 29-name selection pool reversed the ranking of plain momentum and SPY. There is no untouched test period here.

## Method

Start with $1,000 in February 2022 and end November 2026. Rebalance monthly with fractional shares. Charge 5 or 20 basis points on purchases and sales. No taxes, hosting costs or interest. Daily execution data for the individual stocks were unavailable. Use monthly total returns with price signals through two month-ends before each return. Apply a three-month delay from the fiscal period ending month to the preceding month-end, then test five. The data can include restatements and this timing cannot establish the original publication date.

- momentum targets 50% SPY, four direct stock positions up to 10% each ranked by mean 6- and 12-month returns if positive, and 10% GLD above its 10-month average. Unused funds stay in cash.
- earnings adds 0.4 to percentile rank when year-over-year revenue and EPS growth are both positive and accelerating. Missing observations earn no bonus. breakout adds 0.4 for simultaneous six-month highs in the stock and its ratio to SPY. combined applies both.
- no_cash adds direct stock limits to combined. Allow at most two per custom group and reject pairs above 0.8 trailing 12-month correlation. These limits apply at rebalance and exclude indirect SPY holdings.
- no_limits adds the cash rule to combined. Scale SPY and individual stocks to 0%, 50% or 100% of their normal weights based on how many tests pass. SPY must exceed its 10-month average and at least half the stocks must exceed theirs. full uses both controls.
- capped_earnings applies concentration controls to earnings. guarded_earnings also scales risk. Both were exploratory follow-ups.
- The narrower test removes NVDA AMZN GOOGL META AVGO LLY COST XOM from ranking while keeping market breadth unchanged. Excluding 2025 compounds the remaining months without changing trading decisions. The 23 rolling windows overlap.

## Reproduction

Run `python long_only.py` with pandas and NumPy. Third-party inputs are not redistributed. Source tables roll forward. Use archived snapshots if needed.

1. monthly.csv and stocks.csv each have a date column formatted YYYY-MM followed by ticker columns. Use SPY and GLD in the first, the 37 names in GROUPS in the second. Use Jan 2021 through Nov 2026, chronological, percentage points without percent signs, from [PortfoliosLab](https://portfolioslab.com/symbol/AAPL) per ticker. December 2026 is incomplete and excluded.
2. growth.csv has ticker,period,revenue,eps. Use the latest 20 quarterly Period Ending months (YYYY-MM), Revenue Growth and EPS Growth percentages per stock from [Stock Analysis](https://stockanalysis.com/stocks/aapl/financials/?p=quarterly) as available December 23, 2026. Leave unavailable rates blank. Observed 11 missing revenue and 98 missing EPS growth rates across 740 rows.
3. For the separate ETF comparison run etf_lab.simulate on etf_lab.load() with model defensive, trend True, start 2022-02, end 2026-11. The weekly model ended at $2,656.70 versus daily SPY $1,732.00. Its maximum daily drawdown was 16.54%. Monthly drawdowns below miss intramonth lows. SPY uses different entry pricing across datasets.

Historical selection of surviving stocks, revised fundamentals, multiple models and short coverage limit inference. No 2008 or 2020 crash observations in this stock sample. The model does not place orders.

## Recorded simulation

DD uses month-end marks. Sharpe uses zero as the risk-free rate. Annual returns include partial years. The 2026 column starts anew in January. Stress rows begin with lag months and one-way fee fraction.

```text
model USD CAGR% DD% Sharpe cash% feesUSD 2026freshUSD
SPY 1734.58 12.07 -20.24 0.82 0.0 0.5 1082.5
{2022: -13.65, 2023: 26.18, 2024: 24.89, 2025: 17.7, 2026: 8.3}
momentum 2288.35 18.68 -15.9 1.04 2.24 9.75 1105.65
earnings 2297.35 18.78 -15.9 1.04 2.24 13.68 1233.91
{2022: -4.14, 2023: 19.64, 2024: 38.15, 2025: 17.49, 2026: 23.42}
breakout 1837.9 13.42 -12.61 0.93 2.24 22.32 930.3
combined 1893.86 14.13 -12.61 0.97 2.24 20.53 955.94
no_limits 1795.41 12.87 -9.74 1.11 20.08 22.56 952.86
no_cash 1961.43 14.96 -12.66 1.05 2.24 20.55 984.13
full 1862.54 13.73 -8.58 1.22 20.08 21.83 963.85
{2022: 3.86, 2023: 20.72, 2024: 35.14, 2025: 14.03, 2026: -3.6}
capped_earnings 2142.63 17.08 -15.95 1.01 2.24 14.9 1096.54
{2022: -3.61, 2023: 23.23, 2024: 42.84, 2025: 15.14, 2026: 9.68}
guarded_earnings 2043.42 15.93 -10.56 1.13 20.08 17.69 1071.96
{2022: 2.91, 2023: 20.73, 2024: 42.79, 2025: 7.42, 2026: 7.22}
3 0.0005 SPY 1734.58 12.07 -20.24 0.82 0.0 0.5
3 0.0005 full 1862.54 13.73 -8.58 1.22 20.08 21.83
3 0.0005 momentum 2288.35 18.68 -15.9 1.04 2.24 9.75
3 0.0005 earnings 2297.35 18.78 -15.9 1.04 2.24 13.68
3 0.0005 capped_earnings 2142.63 17.08 -15.95 1.01 2.24 14.9
3 0.0005 guarded_earnings 2043.42 15.93 -10.56 1.13 20.08 17.69
3 0.002 SPY 1731.98 12.04 -20.24 0.82 0.0 2.0
3 0.002 full 1781.99 12.7 -8.89 1.14 20.07 85.09
3 0.002 momentum 2244.9 18.21 -16.06 1.01 2.23 38.51
3 0.002 earnings 2231.67 18.07 -16.06 1.0 2.23 53.75
3 0.002 capped_earnings 2077.72 16.33 -16.13 0.98 2.23 58.48
3 0.002 guarded_earnings 1970.93 15.07 -10.74 1.08 20.07 69.27
5 0.0005 SPY 1734.58 12.07 -20.24 0.82 0.0 0.5
5 0.0005 full 1928.2 14.55 -10.6 1.23 20.08 21.79
5 0.0005 momentum 2288.35 18.68 -15.9 1.04 2.24 9.75
5 0.0005 earnings 2177.44 17.47 -15.9 1.11 2.24 14.76
5 0.0005 capped_earnings 2316.84 18.99 -15.95 1.23 2.24 15.87
5 0.0005 guarded_earnings 2224.6 17.99 -7.37 1.46 20.08 19.19
5 0.002 SPY 1731.98 12.04 -20.24 0.82 0.0 2.0
5 0.002 full 1847.01 13.54 -10.91 1.15 20.07 85.0
5 0.002 momentum 2244.9 18.21 -16.06 1.01 2.23 38.51
5 0.002 earnings 2116.31 16.78 -16.06 1.08 2.23 58.01
5 0.002 capped_earnings 2250.44 18.27 -16.13 1.19 2.23 62.33
5 0.002 guarded_earnings 2147.46 17.13 -7.46 1.4 20.07 75.14
Prefix test passed
Direct position, group and correlation checks passed
momentum narrower USD 1628.57 rolling 36m wins 100.0 ex 2025 USD 1922.8
earnings narrower USD 1992.41 rolling 36m wins 100.0 ex 2025 USD 1955.36
capped_earnings narrower USD 2036.82 rolling 36m wins 100.0 ex 2025 USD 1860.85
guarded_earnings narrower USD 1935.01 rolling 36m wins 73.9 ex 2025 USD 1902.2
full narrower USD 1657.77 rolling 36m wins 47.8 ex 2025 USD 1633.42
```
