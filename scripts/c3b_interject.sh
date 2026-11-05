#!/usr/bin/env bash
# One-off (2026-11-05): run the C3b hook (train s0 + held-out check) BEFORE the diagnostic eval of
# C2 v2 s1 ep1, as Phong ordered. The chain's c3b_refine_s0 step died on an unbound $3 (fixed in
# chain_hooks/c3b.sh) and the chain moved on to the diagnostic eval. This script:
#   1. pauses the chain (SIGSTOP on its bash processes),
#   2. interrupts the diagnostic eval cleanly (SIGINT -> exit 130; resumable),
#   3. runs scripts/chain_hooks/c3b.sh (smoke is already done, so train s0 + held-out),
#   4. relaunches the diagnostic eval with --resume and resumes the chain (SIGCONT).
# Steps 4 also run on any exit (trap), so the chain is never left stopped.
#   setsid nohup bash scripts/c3b_interject.sh CHAIN_PIDS EVAL_PID DIAG_RUN_DIR > LOG 2>&1 &
set -uo pipefail
cd "$(dirname "$0")/.."
export LA_VENV="${LA_VENV:-$PWD/.venv312}"
source env/fitlab.env
export TMPDIR="${TMPDIR:-$PWD/runs/tmp}"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
CHAIN_PIDS=$1 EVAL_PID=$2 DIAG_RD=$3
CKPT_DIR=$SHARED/cache/c2/ckpt
STATE_DIR=$SHARED/cache/c2/chain_state

log() { echo "[c3b-interject $(date '+%F %T')] $*"; }
status() { log "$*"; }
free_gb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1 | awk '{print $1/1024}'; }
lt() { awk -v a="$1" -v b="$2" 'BEGIN{exit !(a < b)}'; }
step() {  # step NAME NEED_GB CMD...: wait for NEED_GB free (0 = the job hunts itself), run once
  local name=$1 need=$2; shift 2
  while lt "$(free_gb)" "$need"; do sleep 30; done
  log "$name: running"
  "$@"; local rc=$?
  log "$name: exit $rc"
  [ "$rc" -eq 0 ] || exit "$rc"
}

resume_all() {
  log "relaunching the diagnostic eval (--resume $DIAG_RD)"
  bash scripts/run_eval.sh "$DIAG_RD/config.yaml" --resume "$DIAG_RD" --yes > "$DIAG_RD/launcher_resume.out" 2>&1 \
    || { log "relaunch failed:"; cat "$DIAG_RD/launcher_resume.out"; }
  sleep 5
  kill -CONT $CHAIN_PIDS && log "chain resumed ($CHAIN_PIDS)"
}

kill -STOP $CHAIN_PIDS || { log "cannot stop the chain"; exit 1; }
trap resume_all EXIT
log "chain paused ($CHAIN_PIDS)"
if kill -0 "$EVAL_PID" 2>/dev/null; then
  kill -INT "$EVAL_PID"
  while [ ! -f "$DIAG_RD/exit_code" ]; do sleep 5; done
  log "diagnostic eval stopped, exit $(cat "$DIAG_RD/exit_code")"
fi
( . scripts/chain_hooks/c3b.sh ) || log "c3b hook failed (rc $?)"
