#!/usr/bin/env python
"""Train the C3 coordinate head on shards from scripts/c3_extract.py (backbone never loaded).

    python scripts/c3_train.py --train "$SHARED/cache/c3/train_v1" --val "$SHARED/cache/c3/heldout_v1"

Writes runs/<host>/<stamp>_c3_head/: config.json, metrics.jsonl (one line per epoch),
head.pt (best epoch by val mean IoU to the target), final.json. Validation is teacher-forced:
every box block decoded greedily by (a) the stock independent slots and (b) the head, scored
against its target and the remaining boxes (la.heads.metrics), per dataset.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def load_shards(path: str) -> dict:
    import torch
    files = sorted(glob.glob(os.path.join(path, "shard_*.pt")))
    if not files:
        raise FileNotFoundError(f"no shard_*.pt under {path}")
    parts = [torch.load(f, map_location="cpu") for f in files]
    samples, offs = [], []
    for p in parts:
        offs.append(len(samples))
        samples.extend(p["samples"])
    out = {k: torch.cat([p[k] for p in parts]) for k in ("h", "bins", "cont", "k")}
    out["sample"] = torch.cat([p["sample"] + o for p, o in zip(parts, offs)])
    out["samples"] = samples
    return out


def evaluate(head, data: dict, device: str, batch: int = 1024) -> dict:
    """Greedy, teacher-forced. Returns {dataset: {"stock": summary, "head": summary, "head_bins": ...}}."""
    import torch
    from la.heads.coord_head import independent_decode
    from la.heads.metrics import score_block, summarize
    head.eval()
    preds = {"stock": [], "head": [], "head_bins": []}
    with torch.no_grad():
        for s in range(0, data["h"].shape[0], batch):
            h = data["h"][s:s + batch].to(device)
            preds["stock"].append(independent_decode(head.base_logits(h)).float().cpu())
            bins, cont = head.decode(h)
            preds["head"].append(cont.cpu())
            preds["head_bins"].append(bins.float().cpu())
    preds = {k: torch.cat(v).tolist() for k, v in preds.items()}
    scores: dict[str, dict[str, list]] = {}
    for i in range(len(preds["stock"])):
        smp = data["samples"][int(data["sample"][i])]
        remaining = smp["cont"][int(data["k"][i]):]
        per = scores.setdefault(smp["dataset"], {k: [] for k in preds})
        for k in preds:
            per[k].append(score_block(preds[k][i], remaining))
    out = {ds: {k: summarize(v) for k, v in per.items()} for ds, per in scores.items()}
    allk = {k: [x for per in scores.values() for x in per[k]] for k in preds}
    out["ALL"] = {k: summarize(v) for k, v in allk.items()}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--train", required=True)
    ap.add_argument("--val", required=True)
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--weight-decay", type=float, default=0.01)
    ap.add_argument("--d-model", type=int, default=512)
    ap.add_argument("--layers", type=int, default=2)
    ap.add_argument("--offset-weight", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    import torch
    from la.heads.coord_head import CoordHead, CoordHeadCfg
    from la.runner.rundir import create_run_dir
    from la import tokens as T
    from safetensors import safe_open

    torch.manual_seed(args.seed)
    run_dir = create_run_dir("c3_head")
    print(f"[c3_train] run dir {run_dir}", flush=True)
    tr, va = load_shards(args.train), load_shards(args.val)
    print(f"[c3_train] train {tr['h'].shape[0]} boxes / {len(tr['samples'])} samples, "
          f"val {va['h'].shape[0]} / {len(va['samples'])}", flush=True)

    # Rows <0>..<1000> of the lm_head that produced the shards' stock logits (read directly,
    # so training never loads the 3B backbone).
    key = "language_model.lm_head.weight"
    with open(os.path.join(os.environ["LA_MODEL_DIR"], "model.safetensors.index.json")) as f:
        shard_file = json.load(f)["weight_map"][key]
    with safe_open(os.path.join(os.environ["LA_MODEL_DIR"], shard_file), "pt") as sf:
        w_coord = sf.get_slice(key)[T.COORD_START:T.COORD_END + 1]
    if w_coord.shape[1] != tr["h"].shape[2]:
        raise RuntimeError(f"hidden size mismatch: weights {w_coord.shape[1]} vs shards {tr['h'].shape[2]}")

    cfg = CoordHeadCfg(d_model=args.d_model, n_layers=args.layers, offset_weight=args.offset_weight)
    head = CoordHead(w_coord.float(), cfg).to(args.device)
    n_params = sum(p.numel() for p in head.parameters())
    opt = torch.optim.AdamW(head.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    n = tr["h"].shape[0]
    steps = args.epochs * ((n + args.batch - 1) // args.batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=steps, pct_start=0.05)
    with open(os.path.join(run_dir, "config.json"), "w") as f:
        json.dump({"args": vars(args), "head": asdict(cfg), "n_params": n_params,
                   "n_train": n, "n_val": va["h"].shape[0]}, f, indent=2)

    base = evaluate(head, va, args.device)          # epoch 0 = the zero-initialised head = stock
    print(f"[c3_train] epoch 0 val ALL stock: {json.dumps(base['ALL']['stock'])}", flush=True)
    best, log = -1.0, open(os.path.join(run_dir, "metrics.jsonl"), "w")
    log.write(json.dumps({"epoch": 0, "val": base}) + "\n")
    for ep in range(1, args.epochs + 1):
        head.train()
        perm = torch.randperm(n)
        t0, tot, parts = time.time(), 0.0, {"ce": 0.0, "offset": 0.0}
        for s in range(0, n, args.batch):
            idx = perm[s:s + args.batch]
            loss, p = head.loss(tr["h"][idx].to(args.device), tr["bins"][idx].long().to(args.device),
                                tr["cont"][idx].to(args.device))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(head.parameters(), 1.0)
            opt.step()
            sched.step()
            tot += float(loss.detach()) * len(idx)
            for k in parts:
                parts[k] += p[k] * len(idx)
        val = evaluate(head, va, args.device)
        rec = {"epoch": ep, "train_loss": tot / n, **{f"train_{k}": v / n for k, v in parts.items()},
               "seconds": round(time.time() - t0, 1), "val": val}
        log.write(json.dumps(rec) + "\n")
        log.flush()
        a = val["ALL"]["head"]
        print(f"[c3_train] epoch {ep} loss {rec['train_loss']:.4f} | head mIoU {a['mean_iou_target']:.4f} "
              f"hit@0.95 {a['hit_target@0.95']:.4f} franken {a['rate_franken']:.4f} | stock mIoU "
              f"{val['ALL']['stock']['mean_iou_target']:.4f} franken {val['ALL']['stock']['rate_franken']:.4f}",
              flush=True)
        if a["mean_iou_target"] > best:
            best = a["mean_iou_target"]
            torch.save({"state_dict": head.state_dict(), "cfg": asdict(cfg), "epoch": ep},
                       os.path.join(run_dir, "head.pt"))
    log.close()
    with open(os.path.join(run_dir, "final.json"), "w") as f:
        json.dump({"best_val_mean_iou_target": best, "stock": base["ALL"]["stock"]}, f, indent=2)
    print(f"[c3_train] done, best val mean IoU {best:.4f}; {run_dir}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
