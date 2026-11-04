#!/usr/bin/env bash
# C3 chain without the tmux queue (the coder container has no tmux): extract train shards,
# extract heldout shards, train the head. Each step waits for NEED_GB free VRAM first and
# extraction always passes --resume, so re-running this script after a crash or a container
# reset continues where it stopped (finished extractions are skipped by c3_extract itself).
#   setsid nohup bash scripts/run_c3_chain.sh > runs/$(hostname)/c3_chain_$(date +%m%d_%H%M).log 2>&1 < /dev/null &
#   DRY=1 bash scripts/run_c3_chain.sh     # print the steps only
# Env: PER_TRAIN (1500), PER_HELDOUT (200), EPOCHS (10), NEED_GB (10 for extract, 3 for train),
#      MAX_TRIES per step (20), TAG (v1) -> $SHARED/cache/c3/{train,heldout}_$TAG.
# C3 v2 (visual cross-attention head): HEAD=v2 (TAG defaults to v2) extracts with
#   --visual-states (shards ~35 GB for the default train set, VIS_POOL=2 -> ~9 GB) and trains with
#   scripts/c3_train_v2.py (V1_HEAD: v1 head.pt reported next to v2; EPOCHS default 12).
set -uo pipefail
cd "$(dirname "$0")/.."
export LA_VENV="${LA_VENV:-$PWD/.venv312}"
source env/fitlab.env
export TMPDIR="${TMPDIR:-$PWD/runs/tmp}"; mkdir -p "$TMPDIR"
HEAD=${HEAD:-v1}
if [ "$HEAD" = v2 ]; then TAG=${TAG:-v2}; else TAG=${TAG:-v1}; fi
EXTRA_EXTRACT=()
[ "$HEAD" = v2 ] && EXTRA_EXTRACT=(--visual-states --vis-pool "${VIS_POOL:-1}" --shard-size "${SHARD_SIZE:-5000}")
TRAIN_DIR=$SHARED/cache/c3/train_$TAG
HELD_DIR=$SHARED/cache/c3/heldout_$TAG
MAX_TRIES=${MAX_TRIES:-20}

log() { echo "[c3chain $(date '+%F %T')] $*"; }

free_gb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1 | awk '{print int($1/1024)}'; }

wait_vram() {
  local need=$1 n=0
  while [ "$(free_gb)" -lt "$need" ]; do
    [ $((n % 20)) -eq 0 ] && log "waiting for ${need} GB free (now $(free_gb) GB)"
    n=$((n + 1)); sleep 30
  done
}

step() {  # step NAME NEED_GB CMD...
  local name=$1 need=$2; shift 2
  if [ -n "${DRY:-}" ]; then log "DRY $name (need ${need} GB): $*"; return 0; fi
  for try in $(seq 1 "$MAX_TRIES"); do
    wait_vram "$need"
    log "$name: start (try $try/$MAX_TRIES, free $(free_gb) GB)"
    "$@"; local rc=$?
    log "$name: exit $rc"
    [ $rc -eq 0 ] && return 0
    sleep 600
  done
  return 1
}

log "python $(command -v python), out $TRAIN_DIR $HELD_DIR"
step extract_train "${NEED_GB:-10}" python scripts/c3_extract.py --split train \
  --per-dataset "${PER_TRAIN:-1500}" --out "$TRAIN_DIR" --resume "${EXTRA_EXTRACT[@]}" || exit 1
step extract_heldout "${NEED_GB:-10}" python scripts/c3_extract.py --split heldout \
  --per-dataset "${PER_HELDOUT:-200}" --out "$HELD_DIR" --resume "${EXTRA_EXTRACT[@]}" || exit 1
if [ "$HEAD" = v2 ]; then
  V1_ARGS=()
  [ -n "${V1_HEAD:-}" ] && V1_ARGS=(--v1-head "$V1_HEAD")
  step train_v2 "${TRAIN_NEED_GB:-6}" python scripts/c3_train_v2.py --train "$TRAIN_DIR" --val "$HELD_DIR" \
    --epochs "${EPOCHS:-12}" "${V1_ARGS[@]}" || exit 1
else
  step train 3 python scripts/c3_train.py --train "$TRAIN_DIR" --val "$HELD_DIR" \
    --epochs "${EPOCHS:-10}" || exit 1
fi
log "done"
