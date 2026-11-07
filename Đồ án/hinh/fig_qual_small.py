# Extra report figures (run with PYTHONPATH=src from the repo root).
import json, os, sys
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, FancyArrowPatch
from PIL import Image
from la.data.registry import load_dataset
from la.parse import parse_answer

OUT = sys.argv[1]
R = 'runs/coder-2474802010304/'
STOCK = R + '20261029-1923_p1_bal/preds.jsonl'
V2 = R + '20261103-1027_c2_eval_bal_c2_v2_s0/preds.jsonl'
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = '#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4'
INK, MUTED, GRID = '#222222', '#666666', '#dddddd'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 7, 'axes.edgecolor': INK,
                     'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK})

def clean(ax, grid='y'):
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.5, zorder=0)
    ax.set_axisbelow(True)

# ------------------------------------------------------------ 1. qualitative
def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0

def match(pred, gt, thr=0.5):
    used, ok = set(), []
    for p in pred:
        best, bj = thr, -1
        for j, g in enumerate(gt):
            if j in used:
                continue
            v = iou(p, g)
            if v >= best:
                best, bj = v, j
        ok.append(bj >= 0)
        if bj >= 0:
            used.add(bj)
    tp = sum(ok)
    f1 = 2 * tp / (len(pred) + len(gt)) if (pred or gt) else 1.0
    return ok, f1

def greedy_preds(path, ds, mode):
    out = {}
    for line in open(path):
        r = json.loads(line)
        if r['dataset'] == ds and r['mode'] == mode and r['greedy']:
            w, h = r['image_wh']
            items = parse_answer(r['raw_answer'], w, h).items
            out[r['sample_id']] = [it.xyxy for it in items if it.kind == 'box' and it.xyxy]
    return out

def qual(ds, ax_row, pick=None):
    samples = {s.sample_id: s for s in load_dataset(ds, 'bal')}
    sf, vf, sl = greedy_preds(STOCK, ds, 'fast'), greedy_preds(V2, ds, 'fast'), greedy_preds(STOCK, ds, 'slow')
    best = None
    for sid, s in samples.items():
        if sid not in sf or sid not in vf or sid not in sl:
            continue
        gt = [g.xyxy for g in s.gt if g.kind == 'box' and not g.ignore]
        if not 8 <= len(gt) <= 60:
            continue
        d = match(vf[sid], gt)[1] - match(sf[sid], gt)[1]
        if best is None or d > best[0]:
            best = (d, sid)
    sid = pick or best[1]
    s = samples[sid]
    gt = [g.xyxy for g in s.gt if g.kind == 'box' and not g.ignore]
    im = Image.open(s.image_path).convert('RGB')
    panels = [('fast gốc', sf[sid]), ('fast C2 v2', vf[sid]), ('slow gốc', sl[sid])]
    for ax, (title, pred) in zip(ax_row, panels):
        ax.imshow(im); ax.set_xticks([]); ax.set_yticks([])
        y0 = min(b[1] for b in gt); y1 = max(b[3] for b in gt); pad = 0.03 * im.size[1]
        ax.set_ylim(min(im.size[1], y1 + pad), max(0, y0 - pad))
        for sp in ax.spines.values():
            sp.set_color(GRID)
        if pred is None:
            for b in gt:
                ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False, ec=MAGENTA, lw=0.6))
            ax.set_title(f'{ds}: {title} ({len(gt)} box)', fontsize=6.5, color=INK)
            continue
        ok, f1 = match(pred, gt)
        for b, good in zip(pred, ok):
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False,
                                   ec=BLUE if good else ORANGE, lw=0.6 if good else 0.8))
        ax.set_title(f'{title}\n{len(pred)} box, F1@0.5 = {100 * f1:.0f}', fontsize=6.2, color=INK)
    return sid, best[0] if best else None


fig, axes = plt.subplots(1, 3, figsize=(3.4, 2.1), dpi=300)
print(qual('SROIE', axes))
h = [Rectangle((0, 0), 1, 1, fill=False, ec=c, lw=1.2) for c in (BLUE, ORANGE)]
fig.legend(h, ['Box đúng (IoU ≥ 0.5)', 'Box thừa'], loc='lower center', ncol=2, frameon=False, fontsize=6.2)
fig.tight_layout(rect=(0, 0.05, 1, 1), w_pad=0.3)
fig.savefig(os.path.join(OUT, 'fig15_qual_small.png'), bbox_inches='tight', pad_inches=0.02); plt.close(fig)
