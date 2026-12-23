"""Offline only. python examples/relative_strength.py SPY.csv QQQ.csv
Inputs: daily unadjusted date,open,close,div (cash per share on ex-date).
Use aligned sessions from 2018 through 2025. No splits supported.
Data tested: Alpaca SIP + corporate actions, SPY 2025-12-19 dividend
1.99337 from https://stockanalysis.com/etf/spy/dividend/ .
Fractional shares, dividend reinvestment at ex-date close, idle cash earns
zero, no taxes or hosting charges. No live orders or account access.
"""
import sys
import numpy as np
import pandas as pd


def read(path):
    x = pd.read_csv(path, index_col="date", parse_dates=True).loc["2018":]
    x = x[["open", "close", "div"]]
    if (not x.index.is_monotonic_increasing or x.index.has_duplicates
            or not np.isfinite(x.values).all() or (x["div"] < 0).any()
            or (x[["open", "close"]] <= 0).any().any()):
        raise ValueError("Invalid daily data")
    for year in range(2019, 2026):
        block = x[x.index.year == year]
        if len(block) < 249 or (block["div"] > 0).sum() < 4:
            raise ValueError(f"Check sessions and dividends for {year}")
    # Synthetic total-return units. Today's dividend belongs to overnight holders.
    factor = (1 + x["div"] / x.close).cumprod()
    return x.open * factor.shift(fill_value=1), x.close * factor


def run(op, cl, start, end, model, fee=.0005):
    # Monthly leader among SPY and QQQ above their 200-day trend.
    score = cl.pct_change(126).where(cl > cl.rolling(200).mean())
    signal = score.shift().to_numpy()
    cash = peak = prior = week_base = 1000.
    units = np.zeros(2)
    cooldown = orders = pauses = 0
    worst = 0.
    last = week = None
    resume = False
    for i, day in enumerate(cl.index):
        if not start <= day.year <= end:
            continue
        if day.isocalendar()[:2] != week:
            week, week_base = day.isocalendar()[:2], prior
        prices = op.iloc[i].values
        if model == "SPY":
            target = 0 if last is None else None
        elif cooldown:
            target = -1
        elif last != day.month or resume:
            ranks = np.nan_to_num(signal[i], nan=-np.inf)
            target = int(ranks.argmax()) if ranks.max() > 0 else -1
        else:
            target = None
        last = day.month
        if target is not None and (target < 0 or units[target] == 0):
            if units.any():
                cash += units @ prices * (1-fee)
                units[:] = 0
                orders += 1
            if target >= 0:
                spend = cash if model == "SPY" else max(0, cash-100)
                units[target] = spend / (prices[target]*(1+fee))
                cash -= spend
                orders += int(spend > 0)
        equity = cash + units @ cl.iloc[i].values
        peak = max(peak, equity)
        worst = min(worst, equity/peak-1)
        resume = cooldown == 1
        cooldown = max(0, cooldown-1)
        if model == "guarded" and units.any() and (
                prior-equity >= 15 or week_base-equity >= 30):
            cooldown = 5
            pauses += 1
        prior = equity
    return round(prior, 2), round(100*worst, 2), orders, pauses


if __name__ == "__main__":
    a, b = map(read, sys.argv[1:])
    if not a[0].index.equals(b[0].index):
        raise ValueError("Misaligned sessions")
    op, cl = [pd.concat(pair, axis=1, ignore_index=True) for pair in zip(a,b)]
    print("years fee model ending_USD max_drawdown_pct orders pauses")
    for years in [(2019, 2022), (2023, 2025), (2019, 2025)]:
        for fee in (.0005, .002):
            for model in ("SPY", "rotation", "guarded"):
                print(years, fee, model, *run(op, cl, *years, model, fee))
