#!/usr/bin/env bash
# Resume the P1 dev runs one after another (one GPU job at a time), from any container.
#
#   setsid nohup bash scripts/resume_p1_chain.sh > runs/<host>/p1_chain_$(date +%m%d_%H%M).log 2>&1 < /dev/null &
#
# Each run dir resumes where preds.jsonl stopped (scripts/eval.py skips finished records). A run
# whose exit_code is 0 is skipped. A non-zero exit (e.g. the 60-min free-VRAM wait gave up) is
# retried after RETRY_SLEEP seconds, up to MAX_TRIES times per run.
#
# Containers sharing this NFS dir cannot see each other's processes. So a run whose preds.jsonl
# or status.json changed in the last FRESH_MIN minutes is taken to be running elsewhere and the
# chain refuses to start (FORCE=1 overrides): two writers on one preds.jsonl would corrupt it.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
RUNS_ROOT=${RUNS_ROOT:-$ROOT/runs/coder-2474802010304}
RUNS=${RUNS:-"20261018-0024_p1_dev_a 20261018-0020_p1_dev_b"}
PY=${LA_PY:-$ROOT/.venv312/bin/python}
FRESH_MIN=${FRESH_MIN:-60}
MAX_TRIES=${MAX_TRIES:-20}
RETRY_SLEEP=${RETRY_SLEEP:-600}
FORCE=${FORCE:-0}

say() { echo "[chain $(date '+%F %T')] $*"; }

source env/fitlab.env >/dev/null
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
[ -x "$PY" ] || { say "no python at $PY"; exit 2; }

for r in $RUNS; do
  d=$RUNS_ROOT/$r
  [ -d "$d" ] || { say "missing run dir $d"; exit 2; }
  if [ "$FORCE" != 1 ] && [ -n "$(find "$d/preds.jsonl" "$d/status.json" -mmin -"$FRESH_MIN" 2>/dev/null)" ]; then
    say "$r was written in the last $FRESH_MIN min: running in another container? refusing (FORCE=1 overrides)"
    exit 3
  fi
done

say "host $(hostname), python $PY, runs: $RUNS"
for r in $RUNS; do
  d=$RUNS_ROOT/$r
  if [ "$(cat "$d/exit_code" 2>/dev/null)" = 0 ]; then
    say "$r: exit_code 0, skipped"
    continue
  fi
  for try in $(seq 1 "$MAX_TRIES"); do
    nvidia-smi > "$d/nvidia_smi_resume_$(date +%Y%m%d-%H%M%S).txt" 2>&1
    say "$r: start (try $try/$MAX_TRIES)"
    "$PY" scripts/eval.py --run-dir "$d" 2>&1 | tee -i -a "$d/log.txt"
    rc=${PIPESTATUS[0]}
    echo "$rc" > "$d/exit_code"
    say "$r: exit $rc"
    [ "$rc" = 0 ] && break
    [ "$try" = "$MAX_TRIES" ] && { say "$r: giving up after $MAX_TRIES tries"; exit 1; }
    sleep "$RETRY_SLEEP"
  done
done
say "CHAIN DONE"
