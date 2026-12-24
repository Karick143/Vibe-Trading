# Portfolio C | Offline paper challenger

Status: implemented and tested on synthetic signals. No verified paid-data results. No broker, trading or scheduled changes. Keep subscriber content out of Git. This program reads files only, with no API credentials required.

## Local use

In a private working directory put portfolio_c.py, test_portfolio_c.py, forward_pair.py, etf_lab.py and long_only.py from this branch. Use Python, NumPy and pandas. Run `python test_portfolio_c.py`. Use monthly.csv, stocks.csv and growth.csv in the formats in long_only.md. Extend monthly history through the second month before each target month. Use only growth information public by the decision. Quarterly period cutoffs match Portfolio B.

Run `python portfolio_c.py /private/dated-snapshot 2026-12-23 2026-12` for the original December 28 start only if that snapshot actually existed by the cutoff. Subsequently use a completed UTC cutoff date before the target month. Never backdate a later export. Treat missing snapshots as an unavailable test. If the start is missed, restart all comparisons from a common future open, adjusting the replay start in a separate research copy. No fabricated catch-up results.

## Whitelisted inputs under the snapshot directory

- propicks.json with lastUpdated and screens. At most 45 days old. One screen gives half credit and two give full credit.
- pro-research.json with tickers keyed by symbol and extractedAt within 45 days. Revision score uses up / (up + down). Quality averages growth, profitability and cash flow ratings, then blends equally with fair value upside in percentage points. Verify units before use.
- cache/quiver-insider.json with scrapedAt within 2 days. Use normalized purchase rows only, with a preserved verified fileDate within 30 days, officer and dollar value on the same transaction. PTA normally omits fileDate. Those entries are skipped. Do not infer dates from transactions.
- cache/13f-deltas/SYMBOL.json, refreshed within 30 days, entries from at least two distinct funds with reportPeriod within 160 days. Uses the mean sign of changes in shares. The dated cache must have been captured by the decision date. Report period alone cannot establish availability.
- cache/options-flow.json with individual timestamps no more than one day old, supplemental only. Bullish activity contributes a small bonus, never an option trade.

Timestamps are checked against end of cutoff day UTC. Preserve original snapshots privately and confirm capture provenance separately. Do not send account files, secrets or full directories. Export only information permitted by your subscription. A single eligible paid input allows exploratory ranking. Missing factors receive neutral points. Report coverage and do not treat incomplete coverage as a test of all factors.

## Frozen comparison

The point weights are momentum 25, earnings acceleration 20, revisions 15, valuation and quality 10, insiders 10, institutional changes 10, ProPicks 5, flow 5. Hold 50% SPY, up to four 10% direct stocks, optional 10% GLD, balance cash before costs. Rebalance monthly. Keep B's positive momentum screen, two direct positions per custom group, and 0.80 maximum pairwise correlation. Limits exclude indirect holdings in SPY.

For each month store the tuple returned by choose under YYYY-MM in a private book. Pass aligned total-return daily opening and closing frames using forward_pair.py conventions and that book to paper(op,cl,book,fee) for both 0.0005 and 0.002, starting with virtual $1,000. No calls to live services. For attribution rerun the same 25/20 base with all six added factors set to 0.5. Compare to that control, B and SPY using identical dates. A positive result versus B alone could reflect the different base weights.
