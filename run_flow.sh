#!/usr/bin/env bash
# Fresh empty dev server on :8600, then the UI scenario against it.
cd "$(dirname "$0")"
pkill -f "server.port 8600"; while pgrep -f "server.port 8600" >/dev/null; do sleep 0.5; done
(MAGICBOOK_SEED= PORT=8600 nohup bash -c '. /home/claude/mbenv/bin/activate; ./run_dev.sh' > ../dev2.log 2>&1 &)
for i in $(seq 1 30); do curl -s -o /dev/null localhost:8600 && break; sleep 1; done
PATH=$(echo $PATH | tr ':' '\n' | grep -v mbenv | paste -sd:) python3 tests/e2e_flow.py "$@" 2>&1 | grep -v "proxy\|Allowed\|Use the\|If a host\|fonts\|checkip\|Free plan"
