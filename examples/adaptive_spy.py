"""Offline simulation only. Run python examples/adaptive_spy.py spy.csv
Supply daily SPY CSV with date (YYYY-MM-DD), open, close in ascending order.
For optional Vibe-Trading review, pipe output through:
  vibe-trading run -p "Review these simulation metrics only. Do not use broker tools: $(python examples/adaptive_spy.py spy.csv)"
Uses fractional shares, 5 bp per side, no dividends, interest or taxes.
Daily close checks cannot prevent gap losses. Restarting with a shorter
history resets halts. Never use this script to control a live account.
"""
import csv
import math
import sys
from datetime import date
from statistics import mean, stdev


def simulate(rows):
    prices = []
    cash = peak = prior = week_start = 1000.
    shares = drawdown = trades = 0
    fee = .0005
    halt = previous = week = None
    modes = {}
    for row in rows:
        day = date.fromisoformat(row["date"])
        opening, close = float(row["open"]), float(row["close"])
        if previous and day <= previous:
            raise ValueError("Unsorted or duplicate date")
        if not all(math.isfinite(p) and p > 0 for p in (opening, close)):
            raise ValueError("Invalid price")
        previous = day
        if len(prices) < 200:
            prices.append(close)
            continue
        if len(prices) == 200:
            start, entry = day, opening
        if week != day.isocalendar()[:2]:
            week, week_start = day.isocalendar()[:2], prior
        # Decide from completed bars only. Execute at next open.
        fast, slow = mean(prices[-50:]), mean(prices[-200:])
        vol = stdev(b/a - 1 for a, b in zip(prices[-21:], prices[-20:]))
        if halt:
            mode, target = "halt", 0
        elif prices[-1] < slow or vol > .02:
            mode, target = "defensive", 0
        elif prices[-1] > fast > slow:
            mode, target = "trend", 500
        else:
            mode, target = "mixed", 250
        modes[mode] = modes.get(mode, 0) + 1
        # Size ETF exposure to a $5 one-standard-deviation daily move.
        # This is a volatility budget, not a guaranteed loss limit.
        target = min(target, 5 / max(vol, .001))
        delta = target - shares * opening
        if abs(delta) >= 25 or (target == 0 and shares):
            delta = min(delta, max(0, cash - 100) / (1 + fee))
            cash -= delta + abs(delta) * fee
            shares = 0 if target == 0 else shares + delta / opening
            trades += 1
        equity = cash + shares * close
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
        if not halt and (prior-equity >= 15 or week_start-equity >= 30
                         or peak-equity >= 80):
            halt = day  # liquidate next open, stay flat for rest of run
        prior = equity
        prices.append(close)
    if not modes:
        raise ValueError("Need at least 201 daily bars")
    print(start, day, modes, "orders", trades, "halt", halt)
    print(f"End equity ${prior:.2f}, max drawdown ${drawdown:.2f}, "
          f"SPY buy and hold ${1000*close/entry/(1+fee):.2f}")


if __name__ == "__main__":
    with open(sys.argv[1], newline="") as source:
        simulate(csv.DictReader(source))
