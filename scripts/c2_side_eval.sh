#!/usr/bin/env bash
# Side eval while a C2 training arm waits for VRAM (Phong, 2026-10-31): evaluate an already trained
# arm on bal with partial CPU offload in the VRAM that is left, and yield as soon as the GPU has
# room for the waiting training job, so training still runs alone.
#   setsid nohup bash scripts/c2_side_eval.sh c2_ocr 0 > runs/$(hostname)/c2_side_eval.log 2>&1 < /dev/null &
# The eval run dir is the one run_c2_chain.sh's eval_arm uses ($STATE_DIR/eval_<arm>_s<seed>.run_dir,
# same config), so the chain later resumes it fully resident. Offload changes placement only
# (numerically identical); timings of these records are not comparable.
# Yields (SIGINT to the eval, config restored to resident, exit_code removed) when
#   free VRAM + this eval's share >= the training job's min_free_vram_gb + YIELD_MARGIN_GB,
#   or the training job got the GPU / finished.
# Env: BUDGET_GB (4.0, model.gpu_budget_gb), TRAIN_ARM (c2_ocr_gt_s<seed>), YIELD_MARGIN_GB (0.3), POLL_S (10).
set -uo pipefail
cd "$(dirname "$0")/.."
export LA_VENV="${LA_VENV:-$PWD/.venv312}"
source env/fitlab.env
export TMPDIR="${TMPDIR:-$PWD/runs/tmp}"
ARM=${1:?arm, e.g. c2_ocr}; SEED=${2:?seed}
BUDGET=${BUDGET_GB:-4.0}
SHARE=$(awk -v b="$BUDGET" 'BEGIN{print b + 2.0}')     # measured: budget 5 -> process ~7 GB (offload reserve, context)
MARGIN=${YIELD_MARGIN_GB:-0.3}
POLL=${POLL_S:-10}
STATE_DIR=$SHARED/cache/c2/chain_state
TRAIN_KEY=${TRAIN_ARM:-c2_ocr_gt_s$SEED}
KEY=eval_${ARM}_s$SEED

log() { echo "[side_eval $(date '+%F %T')] $*"; }
free_gb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1 | awk '{print $1/1024}'; }
ge() { awk -v a="$1" -v b="$2" 'BEGIN{exit !(a >= b)}'; }

trd="$(cat "$STATE_DIR/${ARM}_s$SEED.run_dir")" || { log "no run dir for ${ARM}_s$SEED"; exit 1; }
[ "$(cat "$trd/exit_code" 2>/dev/null)" = "0" ] || { log "${ARM}_s$SEED not finished"; exit 1; }
[ -d "$trd/train/seed$SEED/best_adapter" ] || { log "no best_adapter in $trd"; exit 1; }
train_rd="$(cat "$STATE_DIR/$TRAIN_KEY.run_dir")" || { log "no run dir for $TRAIN_KEY"; exit 1; }
[ -f "$train_rd/exit_code" ] && { log "$TRAIN_KEY already ended; nothing to fill in"; exit 0; }
TRAIN_NEED=$(sed -n -E 's/^ *min_free_vram_gb: ([0-9.]+)/\1/p' "$train_rd/config.yaml" | head -1)
log "train $TRAIN_KEY needs $TRAIN_NEED GB; eval budget $BUDGET GB (share ~$SHARE GB)"

# eval run dir, created exactly like run_c2_chain.sh eval_run
f="$STATE_DIR/$KEY.run_dir"
if [ -f "$f" ] && [ -d "$(cat "$f")" ]; then rd="$(cat "$f")"; else
  rd="$(python -m la.runner.rundir create --job "c2_eval_bal_${ARM}_s$SEED")" || exit 1
  sed -e "s#\${P4_RUN_DIR}#$trd#" -e "s#\${SEED}#$SEED#" \
      -e "s/min_free_vram_gb: [0-9.]*/min_free_vram_gb: ${NEED_GB_EVAL:-11}/" configs/c2_eval_bal.yaml > "$rd/config.yaml"
  echo "$rd" > "$f"
fi
[ "$(cat "$rd/exit_code" 2>/dev/null)" = "0" ] && { log "$KEY already done ($rd)"; exit 0; }
[ -f "$rd/config.resident.yaml" ] || cp "$rd/config.yaml" "$rd/config.resident.yaml"

restore() {
  cp "$rd/config.resident.yaml" "$rd/config.yaml" && rm -f "$rd/config.resident.yaml"
  if [ "$(cat "$rd/exit_code" 2>/dev/null)" != "0" ]; then rm -f "$rd/exit_code"; fi   # chain resumes it
  rm -f "$rd/pid"        # else run_eval.sh may see the pid alive (zombie or reused) and refuse
  log "config restored to resident ($rd)"
}

python - "$rd/config.yaml" "$BUDGET" "$SHARE" <<'EOF' || { restore; exit 1; }
import sys, yaml
path, budget, share = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
cfg = yaml.safe_load(open(path))
cfg["model"]["gpu_budget_gb"] = budget
cfg["runtime"].update(min_free_vram_gb=share, wait_free_vram_max_min=1440)
yaml.safe_dump(cfg, open(path, "w"), sort_keys=False)
EOF
bash scripts/run_eval.sh "$rd/config.yaml" --resume "$rd" --yes > "$rd/launcher_side.out" 2>&1 \
  || { cat "$rd/launcher_side.out"; restore; exit 1; }
pid="$(cat "$rd/pid")"
log "eval started: pid $pid, run dir $rd"
started=$(date +%s)

while true; do
  sleep "$POLL"
  if [ -f "$rd/exit_code" ]; then
    log "eval ended by itself, exit $(cat "$rd/exit_code")"; restore; exit 0
  fi
  why=""
  [ -f "$train_rd/exit_code" ] && why="$TRAIN_KEY ended"
  # the training job's last [gpu] line turns into "... MB free, continuing" once it got its VRAM
  [ -z "$why" ] && [ "$(stat -c %Y "$train_rd/log.txt")" -gt "$started" ] && \
    tail -c 20000 "$train_rd/log.txt" | tr '\r' '\n' | grep '\[gpu\]' | tail -1 | grep -q "continuing" \
    && why="$TRAIN_KEY got the GPU"
  fr=$(free_gb)
  # our share counts only once the eval is on the GPU (a pred written since this start);
  # while it still loads it holds ~nothing and yielding would not help the training job
  share=0
  [ -f "$rd/preds.jsonl" ] && [ "$(stat -c %Y "$rd/preds.jsonl")" -gt "$started" ] && share=$SHARE
  [ -z "$why" ] && ge "$(awk -v a="$fr" -v s="$share" 'BEGIN{print a + s}')" \
    "$(awk -v n="$TRAIN_NEED" -v m="$MARGIN" 'BEGIN{print n + m}')" && why="free $fr GB + our ~$share GB fits training"
  [ -z "$why" ] && continue
  log "yielding: $why"
  kill -INT -- "-$pid" 2>/dev/null || kill -INT "$pid" 2>/dev/null
  for _ in $(seq 1 60); do [ -f "$rd/exit_code" ] && break; sleep 5; done
  if [ ! -f "$rd/exit_code" ]; then log "eval did not stop on SIGINT; SIGTERM"; kill -TERM -- "-$pid" 2>/dev/null; sleep 20; fi
  restore
  exit 0
done
