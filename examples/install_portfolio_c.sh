#!/usr/bin/env bash
set -euo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
pta="$(cd "${1:?Pass the PersonalTradeAssistant directory}" && pwd)"
state="$HOME/.local/share/portfolio-c"
units="$HOME/.config/systemd/user"
[[ -f "$pta/quiver/client.js" && -f "$pta/quiver/insider.js" ]]
[[ "$here$pta$HOME" =~ ^[a-zA-Z0-9_./+-]+$ ]] || { echo 'Use simple absolute paths'; exit 1; }
mkdir -p "$state" "$units"
for suffix in service timer; do
  [[ ! -e "$units/portfolio-c.$suffix" ]] || { echo 'Existing unit found. No changes made.'; exit 1; }
done
node -e "if (!require('node:util').parseEnv) process.exit(1)"
python3 -m venv "$state/venv"
"$state/venv/bin/python" -m pip install 'numpy>=1.26,<3' 'pandas>=2.2,<3'
cat > "$state/run" <<'RUN'
#!/usr/bin/env bash
set -euo pipefail
umask 077
state="$HOME/.local/share/portfolio-c"
opts=()
if [[ -d "$state/inputs" ]]; then opts+=(--inputs "$state/inputs"); fi
exec "$state/venv/bin/python" "$1/portfolio_sync.py" "$2" "$state/archive" --refresh "${opts[@]}"
RUN
chmod 700 "$state/run"
cat > "$units/portfolio-c.service" <<UNIT
[Unit]
Description=Private portfolio research archive
[Service]
Type=oneshot
UMask=0077
Environment="PATH=$(dirname "$(command -v node)"):/usr/local/bin:/usr/bin:/bin"
ExecStart="$state/run" "$here" "$pta"
TimeoutStartSec=1000
UNIT
cat > "$units/portfolio-c.timer" <<'UNIT'
[Unit]
Description=Daily private portfolio research
[Timer]
OnCalendar=*-*-* 22:30:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now portfolio-c.timer
systemctl --user start portfolio-c.service
systemctl --user list-timers portfolio-c.timer
