# Cross-asset momentum evaluation

Keep the current paper portfolio unchanged. The challenger missed the 3 percentage point excess return goal on both samples. The annualized gap was 0.73 points with five funds and 1.91 points with 32. Both paired resampling ranges include zero. The five-fund subset ended at $1,949.61 on the same monthly data versus $1,882.19 across 32 funds. The broad strategy's compounded return drops below SPY when 2025 is removed from both realized return series. That diagnostic retains the trading history and signals.

## Reproduce

Use Python with pandas and NumPy. Run `python challenger.py` from examples with local inputs as follows. Source data are not redistributed.

- Use etf_lab.py's five CSV inputs for 2017-01 through 2026-11. Use Alpaca SIP unadjusted open and close, split multipliers and ex-date cash distributions. Count the duplicate QQQ September 19 2022 dividend only once. Fill missing SPY June 15 2018 and December 19 2025 dividends with 1.2456 and 1.99337. Check SMH May 5 2023 and XLK December 5 2025 two-for-one splits.
- For monthly.csv use the [PortfoliosLab monthly returns table](https://portfolioslab.com/symbol/SPY) for each symbol in UNIVERSE, replacing SPY in the URL. Use January 2021 through November 2026, ascending calendar months, first column YYYY-MM, one column per ticker, numeric percentages without percent signs. Exclude annual totals. The website has a moving history window. Compounding the displayed months matched the site's annual totals within 0.16 percentage points. Monthly figures differ from the daily series by up to 0.114 percentage points on overlapping tickers.

## Experiment

At each monthly review rank by mean six- and twelve-month compounded returns. Choose up to four positive scores, weight inversely to trailing 12-month volatility with a 40% cap, reduce exposure for empty slots, and scale down toward 15% annualized volatility. No leverage. Cash earns zero. Assume fractional shares, $10 adjustment threshold, 5 basis points per side, zero taxes and infrastructure costs. Sharpe and Sortino use a zero hurdle. The volatility target cannot cap actual losses.

Daily replay uses previous month-end signals at the first open. The original weekly benchmark strategy uses etf_lab.py unchanged. The broad monthly approximation waits one extra month to avoid a same-close fill. The delay stress adds another observation. Missed reviews skip June and December. Monthly drawdowns miss intramonth losses. Calendar returns include partial first and last years where relevant. Rolling windows overlap. Ten thousand paired three-month circular block resamples estimate sensitivity to ordering and sampling, without correcting for selection. No fresh holdout, no 2008 test, and no evidence of persistent alpha. The current ETF list has survivorship and hindsight bias. Nearby parameter settings are diagnostics only.

## Recorded run

First block uses daily prices from January 2019. Second uses monthly returns from February 2022. The SPY rolling comparison against itself is mechanically zero.

```text
challenger orders 274
SPY
compounded excluding 2025 % 183.67
USD CAGR% DD% Sharpe Sortino rolling36win% [ 3.3392e+03  1.6450e+01 -3.3780e+01  9.0000e-01  1.2700e+00  0.0000e+00]
resampled CAGR gap pp 5/50/95 [0. 0. 0.]
calendar returns % {2019: 33.25, 2020: 18.49, 2021: 28.62, 2022: -18.17, 2023: 26.19, 2024: 24.89, 2025: 17.72, 2026: 8.32}
SMH_GLD
compounded excluding 2025 % 156.35
USD CAGR% DD% Sharpe Sortino rolling36win% [ 4.04588e+03  1.93100e+01 -1.84500e+01  1.19000e+00  1.66000e+00
  5.50000e+01]
resampled CAGR gap pp 5/50/95 [-6.22  2.7  12.01]
calendar returns % {2019: 26.19, 2020: 19.25, 2021: 9.03, 2022: -10.32, 2023: 21.93, 2024: 30.24, 2025: 57.83, 2026: 9.7}
momentum
compounded excluding 2025 % 160.61
USD CAGR% DD% Sharpe Sortino rolling36win% [ 3.50795e+03  1.71800e+01 -2.38900e+01  1.03000e+00  1.46000e+00
  5.00000e+01]
resampled CAGR gap pp 5/50/95 [-5.58  0.69  6.81]
calendar returns % {2019: 16.31, 2020: 31.4, 2021: 26.87, 2022: -18.08, 2023: 15.86, 2024: 22.72, 2025: 34.61, 2026: 15.4}
20 bp SPY 3334.21
{'fee': 0.002} 3419.51
{'delay': 1} 3538.42
{'miss': True} 3643.54
{'k': 3} 3331.68
{'k': 5} 3132.2
{'vol': 0.12} 2896.94
{'vol': 0.18} 3921.44
{'look': 9} 2989.12
challenger orders 244
SPY
compounded excluding 2025 % 47.37
USD CAGR% DD% Sharpe Sortino rolling36win% [ 1.73458e+03  1.20700e+01 -2.02400e+01  8.20000e-01  1.36000e+00
  0.00000e+00]
resampled CAGR gap pp 5/50/95 [0. 0. 0.]
calendar returns % {2022: -13.65, 2023: 26.18, 2024: 24.89, 2025: 17.7, 2026: 8.3}
momentum
compounded excluding 2025 % 28.52
USD CAGR% DD% Sharpe Sortino rolling36win% [ 1.88219e+03  1.39800e+01 -1.38100e+01  9.70000e-01  1.64000e+00
  5.65200e+01]
resampled CAGR gap pp 5/50/95 [-8.71  1.68 13.6 ]
calendar returns % {2022: -7.26, 2023: 13.49, 2024: 12.63, 2025: 46.46, 2026: 8.41}
20 bp SPY 1731.98
{'fee': 0.002} 1792.71
{'delay': 1} 2040.31
{'miss': True} 2130.67
{'k': 3} 1869.05
{'k': 5} 1734.17
{'vol': 0.12} 1759.87
{'vol': 0.18} 1951.43
{'look': 9} 1483.38
five ETFs on same monthly data 1949.61
Prefix and all-negative signal checks passed
```
