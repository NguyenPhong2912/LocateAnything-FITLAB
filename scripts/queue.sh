#!/usr/bin/env bash
# Sequential GPU job queue in one tmux session (la-queue). Jobs run one at a time, in name
# order, each only after every other job of ours has finished (CLAUDE.md: one GPU job).
#
#   scripts/queue.sh start                     start the worker in tmux session la-queue
#   scripts/queue.sh add NAME [NEED_GB] -- CMD  append a job (bash command line); NEED_GB = free
#                                              VRAM to wait for (default 10)
#   scripts/queue.sh status                    pending / running / done / failed + last log lines
#   scripts/queue.sh stop                      worker exits after the current job
#
# State lives in runs/queue/ (gitignored): pending/ running/ done/ failed/ hold NNN-NAME.sh,
# logs/NNN-NAME.log the job output, queue.log the worker's own log. A failed job is moved to
# failed/ and the queue goes on; jobs that need its output must check for it and fail fast.
# Inside a job, `qrun LAUNCHER ARGS...` runs scripts/run_eval.sh / run_train.sh / run_smoke.sh
# and blocks until that run's exit_code exists, returning it.
# Never kills any process or session.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
Q="$ROOT/runs/queue"
SESSION="la-queue"
mkdir -p "$Q"/{pending,running,done,failed,logs}

log() { echo "[queue $(date '+%F %T')] $*" | tee -a "$Q/queue.log"; }

# True while any GPU job of ours runs: a la-* tmux session (not this one) whose run dir has no
# exit_code, or a setsid job (RUN_DIR/pid) that is alive without exit_code.
busy() {
  local s rd pf
  for s in $(tmux ls -F '#{session_name}' 2>/dev/null | grep '^la-' || true); do
    [ "$s" = "$SESSION" ] && continue
    rd="$(tmux show-environment -t "$s" LA_RUN_DIR 2>/dev/null | sed -n 's/^LA_RUN_DIR=//p' || true)"
    if [ -z "$rd" ] || [ ! -f "$rd/exit_code" ]; then return 0; fi
  done
  for pf in "$ROOT"/runs/*/*/pid; do
    [ -f "$pf" ] || continue
    rd="$(dirname "$pf")"
    if [ ! -f "$rd/exit_code" ] && kill -0 "$(cat "$pf")" 2>/dev/null; then return 0; fi
  done
  return 1
}

free_gb() {
  nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits 2>/dev/null | head -1 | awk '{printf "%d", $1/1024}'
}

worker() {
  log "worker started (pid $$)"
  rm -f "$Q/stop"
  while true; do
    if [ -f "$Q/stop" ]; then log "stop requested, exiting"; rm -f "$Q/stop"; exit 0; fi
    local job
    job="$(ls "$Q"/pending/*.sh 2>/dev/null | sort | head -1 || true)"
    if [ -z "$job" ]; then sleep 60; continue; fi
    local name; name="$(basename "$job" .sh)"
    local need; need="$(sed -n 's/^# need_gb: *//p' "$job" | head -1)"; need="${need:-10}"
    local waited=0
    while busy || [ "$(free_gb)" -lt "$need" ]; do
      if [ $((waited % 30)) -eq 0 ]; then
        log "waiting for the GPU before $name (busy=$(busy && echo yes || echo no), free=$(free_gb) GB, need $need GB)"
      fi
      waited=$((waited + 1))
      [ -f "$Q/stop" ] && break
      sleep 60
    done
    [ -f "$Q/stop" ] && continue
    mv "$job" "$Q/running/"
    log "start $name"
    nvidia-smi > "$Q/logs/$name.nvidia_smi_start.txt" 2>&1 || true
    local t0=$SECONDS rc
    ( cd "$ROOT" && unset TMUX && source "$ROOT/scripts/queue_lib.sh" && source "$Q/running/$name.sh" ) \
      > "$Q/logs/$name.log" 2>&1
    rc=$?
    if [ "$rc" -eq 0 ]; then mv "$Q/running/$name.sh" "$Q/done/"; else mv "$Q/running/$name.sh" "$Q/failed/"; fi
    log "end $name rc=$rc after $(( (SECONDS - t0) / 60 )) min"
  done
}

case "${1:-}" in
  start)
    command -v tmux >/dev/null || { echo "tmux not installed" >&2; exit 1; }
    if tmux has-session -t "$SESSION" 2>/dev/null; then echo "$SESSION already running"; exit 0; fi
    tmux new-session -d -s "$SESSION" "bash '$ROOT/scripts/queue.sh' worker"
    echo "started tmux session $SESSION; watch: tmux attach -t $SESSION (detach Ctrl-b d) or scripts/queue.sh status"
    ;;
  worker) worker ;;
  add)
    shift
    name="${1:?usage: queue.sh add NAME [NEED_GB] -- CMD}"; shift
    need=10
    if [ "${1:-}" != "--" ]; then need="${1:?}"; shift; fi
    [ "${1:-}" = "--" ] || { echo "usage: queue.sh add NAME [NEED_GB] -- CMD" >&2; exit 2; }
    shift
    [[ "$name" =~ ^[a-z0-9_]+$ ]] || { echo "NAME must match [a-z0-9_]+" >&2; exit 2; }
    n=$(( $(ls "$Q"/{pending,running,done,failed}/*.sh 2>/dev/null | wc -l) + 1 ))
    f="$Q/pending/$(printf '%03d' "$n")-$name.sh"
    { echo "# queued $(date -Iseconds)"; echo "# need_gb: $need"; echo "set -euo pipefail"; echo "$*"; } > "$f"
    echo "queued $(basename "$f")"
    ;;
  status)
    for d in running pending done failed; do
      echo "== $d"; ls "$Q/$d" 2>/dev/null | sed 's/^/  /'
    done
    echo "== worker"; tmux has-session -t "$SESSION" 2>/dev/null && echo "  $SESSION running" || echo "  not running"
    tail -5 "$Q/queue.log" 2>/dev/null
    ;;
  stop) touch "$Q/stop"; echo "worker will exit after the current job" ;;
  *) sed -n '2,19p' "$0"; exit 2 ;;
esac
