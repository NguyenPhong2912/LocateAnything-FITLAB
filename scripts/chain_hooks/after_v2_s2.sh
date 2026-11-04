# Retry C3 v2 after v2 seed 2 if the after_v2_s1 hook did not finish it (resumable).
if [ ! -f "$SHARED/cache/c3/v2_done" ]; then
  . scripts/chain_hooks/after_v2_s1.sh
fi
