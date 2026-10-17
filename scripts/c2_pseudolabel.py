#!/usr/bin/env python
"""C2 pseudo labels: decode training images in `slow` (AR) mode with the stock decoder.

    python scripts/c2_pseudolabel.py --config configs/c2_ocr.yaml --estimate
    python scripts/c2_pseudolabel.py --config configs/c2_ocr.yaml               # greedy, resumes
    python scripts/c2_pseudolabel.py --config configs/c2_ocr.yaml --samples 2 --limit 200

The image pool is the training pool of the C2 config (same split files, same
max_train_samples quota, eval images already dropped by la.data.splits), minus
`train.distill.gt_datasets` (COCO replay keeps GT). Alternatively `--datasets X Y
--per-dataset N` takes the official train pools directly, dropping eval images by file stem
(as scripts/c3_extract.py does). GT labels are never read for the targets; any image works.

Output: `train.distill.pseudo_path` of the config (or --out), one jsonl row per
(dataset, sample_id, tag) with schema la.c2_pseudo/1 (la.train.distill.make_record):
tag "greedy" (temperature 0) and "s<k>" for --samples K sampled answers (T=--temperature,
top_p 0.9, rng seed la.runner.seeding.derive_seed(k, 0, dataset, sample_id)).
Rows already in the file are skipped (resume); a torn last line is repaired first.
Errors (including OOM) are logged and not written, so a rerun retries them.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _log(msg: str) -> None:
    print(f"[c2_pseudolabel {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def interleave(by_ds: dict[str, list]) -> list:
    """Round-robin over datasets, so --limit stays balanced."""
    out, i = [], 0
    names = sorted(by_ds)
    while any(i < len(by_ds[k]) for k in names):
        for k in names:
            if i < len(by_ds[k]):
                out.append(by_ds[k][i])
        i += 1
    return out


def pool_from_config(cfg) -> dict[str, list]:
    from la.train import loop
    data = loop._load_data(cfg)
    gt = set(cfg.train.distill.gt_datasets)
    by: dict[str, list] = {}
    for key in data.train_pool:
        if key[0] not in gt:
            by.setdefault(key[0], []).append(data.samples[key])
    return by


def pool_from_official(names: list[str], per_dataset: int | None, seed: int) -> dict[str, list]:
    sys.path.insert(0, str(ROOT / "scripts"))
    from c3_extract import eval_stems                   # same leak rule as C3
    from la.data.official import load_official, official_key
    from la.data.registry import data_dir
    by: dict[str, list] = {}
    for name in names:
        leaks = eval_stems(data_dir(), name)
        pool = [s for s in load_official(name) if official_key(s.sample_id) not in leaks]
        pool.sort(key=lambda s: hashlib.sha256(f"{seed}:{s.sample_id}".encode()).hexdigest())
        by[name] = pool[:per_dataset] if per_dataset else pool
    return by


def plan(pool: list, tags: list[str], done: set) -> list[tuple]:
    return [(s, tag) for s in pool for tag in tags if (s.dataset, s.sample_id, tag) not in done]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--config", help="C2 training config (pool, prompt style, short_side, pseudo_path)")
    ap.add_argument("--datasets", nargs="+", help="official pools instead of the config's train pool")
    ap.add_argument("--per-dataset", type=int, default=None)
    ap.add_argument("--pool-seed", type=int, default=0)
    ap.add_argument("--out", help="jsonl path (default: train.distill.pseudo_path of --config)")
    ap.add_argument("--greedy", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--samples", type=int, default=0, help="sampled answers per image (seeds 0..K-1)")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--top-p", type=float, default=0.9)
    ap.add_argument("--repetition-penalty", type=float, default=1.1)
    ap.add_argument("--max-new-tokens", type=int, default=8192)
    ap.add_argument("--limit", type=int, default=None, help="max images (after interleaving datasets)")
    ap.add_argument("--estimate", action="store_true", help="print counts and a time range, no model")
    ap.add_argument("--min-free-vram-gb", type=float, default=9.0)
    ap.add_argument("--wait-free-vram-max-min", type=float, default=60.0)
    a = ap.parse_args(argv)

    from la.train.distill import append_record, done_keys, make_record, repair_jsonl

    cfg = None
    if a.config:
        from la.train.loop import load_train_config
        cfg = load_train_config(a.config)
    if not a.datasets and cfg is None:
        ap.error("--config or --datasets is required")
    out = a.out or (cfg.train.distill.pseudo_path if cfg is not None else None)
    if not out:
        ap.error("--out is required (the config has no train.distill.pseudo_path)")
    out = os.path.expandvars(out)
    prompt_style = cfg.data.prompt_style if cfg is not None else "eval_code"
    short_side = dict(cfg.data.short_side) if cfg is not None else {"COCO": 840}
    model_dir = (cfg.model.dir if cfg is not None else None) or os.environ.get("LA_MODEL_DIR")

    by = pool_from_official(a.datasets, a.per_dataset, a.pool_seed) if a.datasets else pool_from_config(cfg)
    pool = interleave(by)
    if a.limit is not None:
        pool = pool[:a.limit]
    tags = (["greedy"] if a.greedy else []) + [f"s{k}" for k in range(a.samples)]
    if not tags:
        ap.error("nothing to generate: --no-greedy and --samples 0")
    if not a.estimate:
        n_rep = repair_jsonl(out)
        if n_rep:
            _log(f"repaired {out}: dropped {n_rep} torn line(s)")
    done = done_keys(out)
    todo = plan(pool, tags, done)

    from la.runner.estimate import SLOW_TOK_S, tokens_for_sample
    tok = sum(tokens_for_sample(s) for s, _ in todo)     # GT only sizes the estimate
    lo_h = (tok / SLOW_TOK_S[1] + 1.5 * len(todo)) / 3600
    hi_h = (tok / SLOW_TOK_S[0] * 1.6 + 3.0 * len(todo)) / 3600
    counts = {"out": out, "tags": tags, "pool_images": dict(Counter(s.dataset for s in pool)),
              "images": len(pool), "generations_total": len(pool) * len(tags),
              "generations_done": len(pool) * len(tags) - len(todo), "generations_todo": len(todo),
              "est_answer_tokens_todo": tok,
              "est_hours": {"low": round(lo_h, 1), "high": round(hi_h, 1)},
              "est_peak_vram_gb": 9.0,
              "assumptions": f"slow mode {SLOW_TOK_S[0]:.0f}-{SLOW_TOK_S[1]:.0f} tok/s solo (high end x1.6 "
                             "for a shared GPU, notes 2026-10-18: 17 tok/s), answer length from GT "
                             "(data.md §4.2), 1.5-3 s prefill per generation; sampled answers may be "
                             "longer than GT"}
    print(json.dumps(counts, indent=1))
    print(f"ESTIMATE_MAX_MIN={int(hi_h * 60)}")
    print(f"ESTIMATE_VRAM_GB={counts['est_peak_vram_gb']}")
    if a.estimate or not todo:
        return 0

    from la.data.images import load_image
    from la.model import StockDecoder, load_model, prepare
    from la.prompts import build_prompt
    from la.runner import gpu
    from la.runner.seeding import derive_seed
    from la.schemas import GenParams
    from la.turing import TuringPatches

    if not model_dir:
        raise SystemExit("model dir unknown: set $LA_MODEL_DIR or model.dir in the config")
    patches = TuringPatches()            # inference defaults (slice_lm_head on), as in the eval runs
    handle = load_model(model_dir, "float16", patches=patches)
    dec = StockDecoder()
    stats: Counter = Counter()
    t_start = time.time()
    cur_key, inputs = None, None
    for i, (s, tag) in enumerate(todo):
        if not gpu.wait_for_free_vram(a.min_free_vram_gb, a.wait_free_vram_max_min, log=_log):
            _log(f"less than {a.min_free_vram_gb} GB free after waiting; stop (rerun resumes)")
            return 3
        greedy = tag == "greedy"
        seed = None if greedy else derive_seed(int(tag[1:]), 0, s.dataset, s.sample_id)
        gen = GenParams(mode="slow", temperature=0.0 if greedy else a.temperature,
                        top_p=a.top_p, repetition_penalty=a.repetition_penalty,
                        max_new_tokens=a.max_new_tokens)
        try:
            if cur_key != (s.dataset, s.sample_id):
                inputs = None
                prompt = build_prompt(s.task, s.categories, style=prompt_style)
                inputs = prepare(handle, load_image(s), prompt, short_side=short_side.get(s.dataset))
                cur_key = (s.dataset, s.sample_id)
            raw = dec.generate(handle, inputs, gen, seed)
        except Exception as exc:  # noqa: BLE001 - logged, retried on the next run
            stats["error_oom" if gpu.is_oom(exc) else "error"] += 1
            _log(f"{s.dataset}/{s.sample_id} {tag}: {type(exc).__name__}: {str(exc)[:200]}")
            cur_key, inputs = None, None
            if gpu.is_oom(exc):
                gpu.empty_cache()
            continue
        rec = make_record(s.dataset, s.sample_id, tag, raw.new_token_ids, raw.text,
                          mode="slow", temperature=gen.temperature, top_p=gen.top_p,
                          repetition_penalty=gen.repetition_penalty, max_new_tokens=gen.max_new_tokens,
                          rng_seed=seed, terminated=raw.terminated, prompt_style=prompt_style,
                          short_side=short_side.get(s.dataset), prompt_len=int(inputs.prompt_len),
                          t_generate_s=round(float(raw.t_generate_s), 3), model_dir=model_dir,
                          dtype="float16", created=time.strftime("%Y-%m-%dT%H:%M:%S"))
        append_record(out, rec)
        stats["valid" if rec["valid"] else f"invalid_{rec['invalid_reason']}"] += 1
        if (i + 1) % 20 == 0 or i + 1 == len(todo):
            el = time.time() - t_start
            _log(f"{i + 1}/{len(todo)} ({el / (i + 1):.1f} s/gen, eta {el / (i + 1) * (len(todo) - i - 1) / 60:.0f} min) "
                 f"{dict(stats)}")
    _log(f"done: {dict(stats)} -> {out}")
    return 0 if not (stats["error"] or stats["error_oom"]) else 1


if __name__ == "__main__":
    sys.exit(main())
