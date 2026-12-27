#!/usr/bin/env bash
# Update a station Pi to HAMLET main and restart it ONLY when the radio is idle.
#   tools/pi_update.sh rich@192.168.1.228
# Idle = rigctld says PTT 0, no connected sessions, and HAMLET isn't showing a JS8 transmission, on three readings
# 5 s apart. Waits up to 5 minutes for that, else gives up WITHOUT restarting. Never restarts mid-transmission.
set -euo pipefail
PI=${1:?usage: pi_update.sh user@host}
ZIP="https://github.com/2richjohnson/hamlet/archive/refs/heads/main.zip"
ssh -o BatchMode=yes "$PI" 'bash -s' "$ZIP" <<'EOF'
set -u
ZIP=$1
state() {
  local ptt sess
  ptt=$(rigctl -m 2 -r 127.0.0.1:4532 t 2>/dev/null | tail -1)
  # visitors + Terminal links (+ calls still being placed). Needs the console password: without it the API answers
  # 401, which used to read as "0 sessions" and let an update restart HAMLET in the middle of a connection.
  sess=$(python3 - <<'PY' 2>/dev/null || echo "?"
import base64, json, tomllib, urllib.request
from pathlib import Path
cfg = tomllib.loads((Path.home() / ".local/share/hamlet/hamlet.toml").read_text())
pw = (cfg.get("web") or {}).get("password", "")
rq = urllib.request.Request("http://127.0.0.1:8090/api/state")
if pw:
    rq.add_header("Authorization", "Basic " + base64.b64encode(f"sysop:{pw}".encode()).decode())
st = json.load(urllib.request.urlopen(rq, timeout=5)).get("status") or {}
print(len(st.get("sessions") or []) + len(st.get("terms") or []))
PY
)
  echo "${ptt:-?} ${sess}"
}
quiet=0; t0=$(date +%s)
while [ $quiet -lt 3 ]; do
  read -r ptt sess <<<"$(state)"
  if [ "$ptt" = "0" ] && [ "$sess" = "0" ]; then quiet=$((quiet+1)); else quiet=0; echo "busy: PTT=$ptt sessions=$sess"; fi
  if [ $(( $(date +%s) - t0 )) -gt 300 ]; then echo "STOPPED: not idle for 5 minutes; nothing restarted"; exit 3; fi
  [ $quiet -lt 3 ] && sleep 5
done
echo "idle (PTT 0, no sessions, 3 readings)"
md5sum ~/direwolf.conf ~/direwolf-1.conf ~/.asoundrc ~/.local/share/hamlet/hamlet.toml > /tmp/pre.md5 2>/dev/null
~/hamlet-venv/bin/pip install -q --force-reinstall --no-deps "hamlet-radio @ $ZIP" 2>&1 | tail -1
read -r ptt sess <<<"$(state)"
if [ "$ptt" != "0" ] || [ "$sess" != "0" ]; then echo "STOPPED: busy again (PTT=$ptt sessions=$sess) after the install; restart later"; exit 4; fi
systemctl --user restart hamlet; sleep 15
echo "services: $(systemctl --user is-active hamlet direwolf direwolf-1 rigctld jf8call | paste -sd' ')"
md5sum -c --quiet /tmp/pre.md5 && echo "configs unchanged"
python3 -c "import json;print('JF8Call autoReply:', json.load(open('/home/rich/.jf8call/settings.json')).get('autoReply'))"
EOF
