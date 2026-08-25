#!/usr/bin/env bash
# Bootstrap collection on a fresh Mac. Idempotent -- safe to re-run.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$ROOT/.venv/bin/python"
AGENTS="$HOME/Library/LaunchAgents"

echo "==> vermonter setup in $ROOT"

# --- python environment ---------------------------------------------------
if [ ! -x "$PY" ]; then
  echo "--> creating venv"
  python3 -m venv "$ROOT/.venv"
fi
echo "--> installing dependencies"
"$ROOT/.venv/bin/pip" install --quiet --upgrade pip
"$ROOT/.venv/bin/pip" install --quiet playwright pycryptodome pandas scikit-learn

# --- browser for cookie minting -------------------------------------------
if [ -d "/Applications/Google Chrome.app" ]; then
  echo "--> using system Google Chrome"
else
  echo "--> Chrome not found; downloading Playwright Chromium (~150MB)"
  "$ROOT/.venv/bin/playwright" install chromium
fi

# --- environment warnings -------------------------------------------------
TZ_NAME="$(date +%Z)"
if [ "$TZ_NAME" != "EDT" ] && [ "$TZ_NAME" != "EST" ]; then
  echo "!!  timezone is $TZ_NAME, not US Eastern."
  echo "    Hour-of-day features assume Penn Station local time. Fix with:"
  echo "      sudo systemsetup -settimezone America/New_York"
fi

if pmset -g | grep -qE '^\s*sleep\s+[1-9]'; then
  echo "!!  this machine sleeps. The watcher cannot collect while asleep, and"
  echo "    missed postings are unrecoverable after ~6 days. Disable with:"
  echo "      sudo pmset -a sleep 0 disksleep 0"
fi

# --- cookies --------------------------------------------------------------
echo "--> minting Akamai cookies"
"$PY" "$ROOT/refresh_cookies.py"

# --- launchd agents (paths generated, never hardcoded) --------------------
mkdir -p "$AGENTS" "$ROOT/logs" "$ROOT/data"

emit_plist() {
  local label="$1" script="$2" extra="$3"
  cat > "$AGENTS/$label.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>$label</string>
    <key>ProgramArguments</key>
    <array><string>$PY</string><string>$ROOT/$script</string></array>
    <key>WorkingDirectory</key><string>$ROOT</string>
    <key>RunAtLoad</key><true/>
$extra
    <key>StandardOutPath</key><string>$ROOT/logs/${label##*.}.log</string>
    <key>StandardErrorPath</key><string>$ROOT/logs/${label##*.}.err</string>
</dict>
</plist>
PLIST
  launchctl unload "$AGENTS/$label.plist" 2>/dev/null || true
  launchctl load "$AGENTS/$label.plist"
  echo "--> loaded $label"
}

emit_plist com.vermonter.watch watch.py \
'    <key>KeepAlive</key><true/>
    <key>ThrottleInterval</key><integer>30</integer>
    <key>EnvironmentVariables</key><dict><key>WATCH_INTERVAL</key><string>60</string></dict>'

emit_plist com.vermonter.collect collect.py \
'    <key>StartInterval</key><integer>21600</integer>'

echo
echo "==> verifying"
"$PY" "$ROOT/health.py"
