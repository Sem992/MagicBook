#!/usr/bin/env bash
pkill -f "streamlit run" ; while pgrep -f "streamlit run" >/dev/null; do sleep 0.5; done
. /home/claude/mbenv/bin/activate; cd "$(dirname "$0")" && (PORT=8599 nohup ./run_dev.sh > ../dev.log 2>&1 &); sleep 5
