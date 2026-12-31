#!/bin/bash
# whole.sh OUT [FROM]: the whole game in one run, from power-on (FROM 0), a tape a step
cd "$(dirname "$0")"; export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OUT=$1
rm -rf ~/fusion-play/sv/$1; mkdir -p ~/fusion-play/$1
nice -n 5 python3 steps.py ${2:-0} 110 > ~/fusion-play/$1.log 2>&1; tail -4 ~/fusion-play/$1.log | cut -c1-600