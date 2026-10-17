#!/usr/bin/env python
"""Extract teacher-forced box-block hidden states for the C3 coordinate head (GPU, frozen model).

    python scripts/c3_extract.py --datasets SROIE HierText DocLayNet COCO --per-dataset 1500 \
        --split train --out "$SHARED/cache/c3/train_v1"

For each official train sample (eval images dropped by file stem / page hash), builds the
NTP + MTP training sequence with EVERY block kept, runs the frozen backbone once under the
training mask, and stores for each box block the final-norm hidden states of the four
coordinate rows. Shards: <out>/shard_XXXXX.pt with
  h [N, 4, D] fp16 · bins [N, 4] int16 · cont [N, 4] fp32 (unrounded, bin units) ·
  k [N] int32 (emission index) · sample [N] int32 (index into `samples`) ·
  samples [{dataset, sample_id, cont: all boxes of the sample in emission order}]
plus <out>/meta.json (args, counts, stock slot accuracy as a sanity check).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

EVAL_DIRS = {"SROIE": "sroie", "HierText": "hiertext", "DocLayNet": "doclaynet", "COCO": "coco"}


def eval_stems(data_dir: str, name: str) -> set[str]:
    """File stems of every eval image of `name` (Rex names DocLayNet pages by their sha256)."""
    root = os.path.join(data_dir, name, EVAL_DIRS[name])
    out: set[str] = set()
    for _, _, files in os.walk(root):
        out.update(os.path.splitext(f)[0] for f in files)
    return out


def in_heldout(sample_id: str, seed: int, frac: float) -> bool:
    h = hashlib.sha256(f"c3:{seed}:{sample_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64 < frac


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--datasets", nargs="+", default=["SROIE", "HierText", "DocLayNet", "COCO"])
    ap.add_argument("--per-dataset", type=int, default=1500, help="max samples per dataset")
    ap.add_argument("--split", choices=["train", "heldout"], default="train")
    ap.add_argument("--heldout-frac", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--order", default="original", help="box order policy (la.train.order)")
    ap.add_argument("--max-seq-len", type=int, default=8192)
    ap.add_argument("--shard-size", type=int, default=20000, help="box records per shard")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    import torch
    from la.data.official import load_official, official_key
    from la.data.registry import data_dir
    from la.heads.features import sample_boxes
    from la.model import load_model
    from la.train.dataset import ItemBuilder, stable_seed
    from la.train.forward import vision_embeds
    from la.train.mask import install_training_mask
    from la.turing import TuringPatches
    from la import tokens as T

    os.makedirs(args.out, exist_ok=True)
    handle = load_model(os.environ["LA_MODEL_DIR"], "float16",
                        patches=TuringPatches(vit_sdpa=True, slice_lm_head=False, share_rope=True))
    install_training_mask(handle)
    handle.model.eval()
    lm = handle.model.language_model
    if float(getattr(lm.config, "attention_dropout", 0.0)) != 0.0:
        raise RuntimeError("attention_dropout must be 0: lm runs in train mode for the mask path")
    lm.train()                                   # training mask path; no dropout in this model
    builder = ItemBuilder(handle, short_side={"COCO": 840}, max_seq_len=args.max_seq_len, max_blocks=-1)
    w_coord = lm.lm_head.weight[T.COORD_START:T.COORD_END + 1]

    buf: dict[str, list] = {"h": [], "bins": [], "cont": [], "k": [], "sample": []}
    samples_meta: list[dict] = []
    counts: dict[str, dict] = {}
    n_shard, n_rec, correct = 0, 0, 0

    def flush() -> None:
        nonlocal n_shard
        if not buf["h"]:
            return
        shard = {"h": torch.cat(buf["h"]), "bins": torch.cat(buf["bins"]),
                 "cont": torch.cat(buf["cont"]), "k": torch.cat(buf["k"]),
                 "sample": torch.cat(buf["sample"]), "samples": list(samples_meta)}
        tmp = os.path.join(args.out, f"shard_{n_shard:05d}.pt.tmp")
        torch.save(shard, tmp)
        os.replace(tmp, tmp[:-4])
        n_shard += 1
        for v in buf.values():
            v.clear()
        samples_meta.clear()

    t0 = time.time()
    for name in args.datasets:
        leaks = eval_stems(data_dir(), name)
        pool = [s for s in load_official(name)
                if official_key(s.sample_id) not in leaks
                and in_heldout(s.sample_id, args.seed, args.heldout_frac) == (args.split == "heldout")]
        pool.sort(key=lambda s: hashlib.sha256(f"{args.seed}:{s.sample_id}".encode()).hexdigest())
        c = counts.setdefault(name, {"pool": len(pool), "used": 0, "dropped_long": 0,
                                     "no_box": 0, "boxes": 0})
        for s in pool:
            if c["used"] >= args.per_dataset:
                break
            rng = random.Random(stable_seed("c3", args.seed, name, s.sample_id))
            item = builder.build(s, args.order, rng)
            if item is None:
                c["dropped_long"] += 1
                continue
            ans = item.seq.input_ids[len(item.prepared.input_ids[0]):item.seq.x0_len]
            sb = sample_boxes(s, item.seq, ans)
            if not sb.blocks:
                c["no_box"] += 1
                continue
            dev = item.prepared.pixel_values.device
            with torch.no_grad():
                vit = vision_embeds(handle, item.prepared.pixel_values, item.prepared.image_grid_hws)
                ids = torch.tensor([item.seq.input_ids], dtype=torch.long, device=dev)
                pos = torch.tensor([item.seq.position_ids], dtype=torch.long, device=dev)
                emb = lm.model.embed_tokens(ids)
                emb = emb.masked_scatter((ids == T.IMG_CONTEXT).unsqueeze(-1), vit.to(emb.dtype))
                hid = lm.model(inputs_embeds=emb, position_ids=pos, use_cache=False,
                               return_dict=True).last_hidden_state[0]
                rows = torch.tensor([b.row for b in sb.blocks], device=dev)
                h = hid[rows.unsqueeze(1) + torch.arange(4, device=dev)]          # [n, 4, D]
                bins = torch.tensor([b.bins for b in sb.blocks], device=dev)
                correct += int(((h @ w_coord.t()).argmax(-1) == bins).sum())
            si = len(samples_meta)
            samples_meta.append({"dataset": name, "sample_id": s.sample_id, "cont": sb.cont})
            n = len(sb.blocks)
            buf["h"].append(h.to(torch.float16).cpu())
            buf["bins"].append(bins.to(torch.int16).cpu())
            buf["cont"].append(torch.tensor(sb.cont, dtype=torch.float32))
            buf["k"].append(torch.tensor([b.k for b in sb.blocks], dtype=torch.int32))
            buf["sample"].append(torch.full((n,), si, dtype=torch.int32))
            c["used"] += 1
            c["boxes"] += n
            n_rec += n
            if sum(len(x) for x in buf["k"]) >= args.shard_size:
                flush()
            if c["used"] % 100 == 0:
                print(f"[c3_extract {time.strftime('%H:%M:%S')}] {name} {c['used']}/{min(len(pool), args.per_dataset)} "
                      f"samples, {n_rec} boxes, stock slot acc {correct / max(1, 4 * n_rec):.3f}", flush=True)
        print(f"[c3_extract] {name}: {c}", flush=True)
    flush()
    meta = {"args": vars(args), "counts": counts, "n_records": n_rec, "n_shards": n_shard,
            "stock_slot_acc": correct / max(1, 4 * n_rec), "hidden_size": int(w_coord.shape[1]),
            "seconds": round(time.time() - t0, 1)}
    with open(os.path.join(args.out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
