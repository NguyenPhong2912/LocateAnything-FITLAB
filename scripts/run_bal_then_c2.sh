#!/usr/bin/env bash
# One-off ordering (2026-10-29): let the running C2 pseudo-label job finish, then run the stock
# p1_bal baseline (configs/p1_bal.yaml, run dir in runs/<host>/p1_bal_rundir.txt, pre-seeded
# with the P1 records of bal images), then continue the C2 chain (it skips pseudo labels once
# their .done marker exists). One GPU job of ours at a time.
#   setsid nohup bash scripts/run_bal_then_c2.sh > runs/$(hostname)/bal_c2_$(date +%m%d_%H%M).log 2>&1 < /dev/null &
set -uo pipefail
cd "$(dirname "$0")/.."
export LA_VENV="${LA_VENV:-$PWD/.venv312}"
source env/fitlab.env
export TMPDIR="${TMPDIR:-$PWD/runs/tmp}"; mkdir -p "$TMPDIR"
RD="$(cat "runs/$(hostname)/p1_bal_rundir.txt")"

log() { echo "[bal_c2 $(date '+%F %T')] $*"; }

n=0
while pgrep -f "scripts/c2_pseudolabel.py|run_c2_chain.sh" > /dev/null; do
  [ $((n % 60)) -eq 0 ] && log "waiting for the C2 pseudo-label job to finish"
  n=$((n + 1)); sleep 60
done

for try in $(seq 1 20); do
  if [ "$(cat "$RD/exit_code" 2>/dev/null)" = "0" ]; then break; fi
  log "p1_bal: launch (try $try/20), run dir $RD"
  bash scripts/run_eval.sh configs/p1_bal.yaml --resume "$RD" --yes || { log "launcher refused"; sleep 600; continue; }
  sleep 30
  while [ ! -f "$RD/exit_code" ]; do sleep 60; done
  log "p1_bal: exit $(cat "$RD/exit_code")"
  [ "$(cat "$RD/exit_code")" = "0" ] || sleep 600
done
[ "$(cat "$RD/exit_code" 2>/dev/null)" = "0" ] || { log "p1_bal did not finish; C2 chain not started"; exit 1; }

log "starting the C2 chain"
exec bash scripts/run_c2_chain.sh
