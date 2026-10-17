"""Scoring of one decoded box block against the boxes still to be emitted (pure Python).

Teacher forcing fixes the prefix, but the model may legitimately pick another remaining
box as "next" (row order vs column order). So each prediction is scored twice: against
its own target and against the best remaining box. A prediction that matches no
remaining box but whose x-interval matches one remaining box and whose y-interval
matches a different one is a Frankenbox: the mixing error of independent slots.
All boxes are (x1, y1, x2, y2) in bin units.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

Box = Sequence[float]

IOU_THRS = (0.5, 0.75, 0.95)


def iou(a: Box, b: Box) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1]) + max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def interval_iou(a0: float, a1: float, b0: float, b1: float) -> float:
    inter = max(0.0, min(a1, b1) - max(a0, b0))
    union = max(a1, b1) - min(a0, b0)
    return inter / union if union > 0 else 0.0


@dataclass(frozen=True)
class BlockScore:
    iou_target: float
    iou_set: float          # best IoU over the remaining boxes (target included)
    kind: str               # hit | alt | franken | miss


def score_block(pred: Box, remaining: Sequence[Box], match: float = 0.5) -> BlockScore:
    """remaining[0] is the target; the rest are the boxes emitted after it."""
    if not remaining:
        raise ValueError("remaining must contain the target")
    ious = [iou(pred, r) for r in remaining]
    it, iset = ious[0], max(ious)
    if it >= match:
        kind = "hit"
    elif iset >= match:
        kind = "alt"
    else:
        xs = {i for i, r in enumerate(remaining) if interval_iou(pred[0], pred[2], r[0], r[2]) >= match}
        ys = {i for i, r in enumerate(remaining) if interval_iou(pred[1], pred[3], r[1], r[3]) >= match}
        kind = "franken" if any(i != j for i in xs for j in ys) else "miss"
    return BlockScore(it, iset, kind)


def summarize(scores: Iterable[BlockScore]) -> dict:
    s = list(scores)
    n = len(s)
    if n == 0:
        return {"n": 0}
    out = {"n": n, "mean_iou_target": sum(x.iou_target for x in s) / n,
           "mean_iou_set": sum(x.iou_set for x in s) / n}
    for t in IOU_THRS:
        out[f"hit_target@{t}"] = sum(x.iou_target >= t for x in s) / n
        out[f"hit_set@{t}"] = sum(x.iou_set >= t for x in s) / n
    for k in ("hit", "alt", "franken", "miss"):
        out[f"rate_{k}"] = sum(x.kind == k for x in s) / n
    return out


def mean_std(values: Sequence[float]) -> tuple[float, float]:
    if not values:
        return math.nan, math.nan
    m = sum(values) / len(values)
    return m, math.sqrt(sum((v - m) ** 2 for v in values) / len(values))
