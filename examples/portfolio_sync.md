# Private research collector

Use the Linux host running PersonalTradeAssistant (PTA). No dashboard login, trading access, or uploads are needed for local collection. Requires a working systemd user manager, Node 22+, Python 3.10+ with venv and a Quiver subscription permitting these API calls. Run from the PTA root with the checkout in a separate, persistent directory.

```bash
git clone --single-branch --branch research/adaptive-spy-sim https://github.com/Karick143/Vibe-Trading.git "$HOME/vibe-paper"
bash "$HOME/vibe-paper/examples/install_portfolio_c.sh" "$PWD"
systemctl --user status portfolio-c.timer
journalctl --user -u portfolio-c.service -n 15
```

The installer creates a private virtual environment, installs NumPy and pandas, then enables a daily 22:30 UTC timer and starts a first collection. Ensure the user manager remains running between login sessions. To stop collection run `systemctl --user disable --now portfolio-c.timer`. The installer refuses to overwrite existing unit files.

The refresh uses PTA's local QUIVER_API_TOKEN via the existing client. It requests insider data once and up to four 13F updates per run, rotating across base and previously observed symbols. Check subscription allowance. InvestingPro and options files are ingested when updated locally. No automated InvestingPro download. No account credentials or subscriber snapshots are uploaded. Monitor private archive disk use because old files are retained. Failures return nonzero. Check manifest.json before using a snapshot.

Snapshots are stored in ~/.local/share/portfolio-c/archive by observation time. Without inputs, the service archives and counts candidates only. To enable private ranking, populate ~/.local/share/portfolio-c/inputs with monthly.csv, stocks.csv and growth.csv per long_only.md. Maintain monthly. Include extra.csv and extra_growth.csv for new symbols in the same formats, without duplicates. Optional groups.json maps extra tickers to zero-based long_only.GROUPS indices. Supply 12 monthly returns through two months before target and at least two recent fiscal observations before the lag cutoff. Missing EPS growth earns no bonus. Candidates without history or classification are deferred. Missing required base data stops ranking.

For offline use run `python portfolio_sync.py /absolute/PTA /private/archive --inputs /private/inputs` from examples. No network calls without --refresh. Only run with trusted PTA source and cache directories. Paper targets are in paper.json alongside each successful ranked snapshot. B remains fixed at its original universe. C and neutral use the expanded pool. The second item in each tuple denotes GLD eligibility. No code here places trades. Share only a permitted paper.json privately before the next month's open for the separate tracker. There is no automatic connection between the private archive and ChatGPT.
