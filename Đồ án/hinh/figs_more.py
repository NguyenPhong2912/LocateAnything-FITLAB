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
    panels = [('Nhãn thật', None), ('fast – gốc', sf[sid]), ('fast – C2 v2', vf[sid]), ('slow – gốc', sl[sid])]
    for ax, (title, pred) in zip(ax_row, panels):
        ax.imshow(im); ax.set_xticks([]); ax.set_yticks([])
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
        ax.set_title(f'{title}: {len(pred)} box, F1@0.5 {100 * f1:.0f}', fontsize=6.5, color=INK)
    return sid, best[0] if best else None

fig, axes = plt.subplots(2, 4, figsize=(7.0, 4.9), dpi=300, gridspec_kw={'height_ratios': [1.83, 0.62]})
info = [qual('SROIE', axes[0]), qual('Dense200', axes[1])]
h = [Rectangle((0, 0), 1, 1, fill=False, ec=c, lw=1.2) for c in (MAGENTA, BLUE, ORANGE)]
fig.legend(h, ['Nhãn thật', 'Box đúng (IoU ≥ 0.5)', 'Box thừa (FP)'], loc='lower center', ncol=3,
           frameon=False, fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(os.path.join(OUT, 'fig9_qual.png')); plt.close(fig)
print('qual picks', info)

# ------------------------------------------------------------ 2. speed vs quality
DS = ['SROIE', 'HierText', 'DocLayNet', 'Dense200', 'COCO']
F1 = {'SROIE': (38.1, 38.0, 66.2), 'HierText': (29.5, 29.7, 46.6), 'DocLayNet': (67.1, 77.5, 79.5),
      'Dense200': (47.9, 62.2, 65.4), 'COCO': (77.7, 77.2, 77.4)}
SP = {'SROIE': (3.61, 2.53), 'HierText': (2.77, 2.64), 'DocLayNet': (3.24, 2.15), 'Dense200': (4.28, 2.74),
      'COCO': (2.23, 1.71)}
COL = dict(zip(DS, [BLUE, ORANGE, AQUA, YELLOW, MAGENTA]))
fig, ax = plt.subplots(figsize=(3.4, 2.5), dpi=300)
for ds in DS:
    xs = [1.0, SP[ds][1], SP[ds][0]]; ys = [F1[ds][2], F1[ds][1], F1[ds][0]]
    ax.plot(xs, ys, color=COL[ds], lw=1.5, zorder=2)
    for x, y, mk in zip(xs, ys, ['o', 's', '^']):
        ax.scatter([x], [y], s=22, marker=mk, color=COL[ds], edgecolor='white', lw=0.8, zorder=3)
    off = {'COCO': (2, 5), 'HierText': (6, -6), 'DocLayNet': (5, -2), 'Dense200': (-4, -10), 'SROIE': (5, -2)}[ds]
    ax.annotate(ds, (xs[-1], ys[-1]), xytext=off, textcoords='offset points', fontsize=6.3, color=INK)
for mk, lab in zip(['o', 's', '^'], ['slow', 'hybrid', 'fast']):
    ax.scatter([], [], marker=mk, color=MUTED, s=22, label=lab)
ax.legend(frameon=False, fontsize=6.3, loc='upper right', ncol=1)
ax.set_xlabel('Tăng tốc so với slow (lần)'); ax.set_ylabel('F1@mIoU (×100)')
ax.set_xlim(0.8, 5.0); ax.set_ylim(20, 90); clean(ax, 'both')
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'fig10_tradeoff.png')); plt.close(fig)

# ------------------------------------------------------------ 3. error composition (C5, sampled seeds)
# % of predictions: tp, dup, franken, loc, bg  (results/c5_dev.md)
C5 = {('SROIE', 'fast'): (77.0, 0.1, 3.2, 8.6, 11.1), ('SROIE', 'slow'): (96.9, 0.0, 1.3, 1.5, 0.4),
      ('HierText', 'fast'): (63.3, 0.2, 2.3, 4.9, 29.3), ('HierText', 'slow'): (89.5, 0.3, 2.3, 3.5, 4.5),
      ('DocLayNet', 'fast'): (82.1, 0.4, 1.7, 5.3, 10.5), ('DocLayNet', 'slow'): (85.9, 0.0, 0.7, 3.8, 9.5),
      ('Dense200', 'fast'): (48.5, 0.4, 2.9, 9.9, 38.4), ('Dense200', 'slow'): (93.0, 0.8, 2.4, 3.1, 0.7),
      ('COCO', 'fast'): (88.3, 0.0, 0.0, 1.3, 10.4), ('COCO', 'slow'): (93.9, 0.0, 0.0, 1.9, 4.2)}
KINDS = ['Đúng', 'Trùng', 'Ghép lai', 'Lệch vị trí', 'Nền']
KCOL = [BLUE, MAGENTA, YELLOW, AQUA, ORANGE]
fig, ax = plt.subplots(figsize=(3.4, 2.6), dpi=300)
labels, y = [], 0
for ds in DS:
    for mode in ('fast', 'slow'):
        left = 0
        for v, c in zip(C5[(ds, mode)], KCOL):
            ax.barh(y, v, left=left, color=c, height=0.72, edgecolor='white', lw=0.5, zorder=2)
            left += v
        labels.append(f'{ds} {mode}'); y += 1
    y += 0.5
ys = [i + 0.5 * (i // 2) for i in range(len(labels))]
ax.set_yticks(ys); ax.set_yticklabels(labels, fontsize=6.2); ax.invert_yaxis()
ax.set_xlim(0, 100); ax.set_xlabel('Tỉ lệ trên số box dự đoán (%)')
ax.legend([Rectangle((0, 0), 1, 1, color=c) for c in KCOL], KINDS, ncol=5, fontsize=5.8, frameon=False,
          loc='upper center', bbox_to_anchor=(0.42, 1.12), handlelength=1, columnspacing=0.7)
clean(ax, 'x'); fig.tight_layout(); fig.savefig(os.path.join(OUT, 'fig11_errors.png')); plt.close(fig)

# ------------------------------------------------------------ 4. NTP vs MTP coordinate precision
D4 = ['SROIE', 'HierText', 'DocLayNet', 'COCO', 'Tất cả']
MTP = [62.9, 59.4, 77.7, 17.6, 58.8]; NTP = [66.0, 70.0, 85.1, 30.2, 67.7]; RS8 = [64.0, 61.4, 78.5, 18.7, 60.4]
fig, ax = plt.subplots(figsize=(3.4, 2.1), dpi=300)
x = np.arange(len(D4)); w = 0.26
for i, (lab, v, c) in enumerate([('MTP', MTP, BLUE), ('MTP chấm lại ±8 bin', RS8, AQUA),
                                 ('NTP (có tiền tố)', NTP, ORANGE)]):
    ax.bar(x + (i - 1) * w, v, w * 0.92, color=c, label=lab, zorder=2)
ax.set_xticks(x); ax.set_xticklabels(D4, fontsize=6.5)
ax.set_ylabel('Tọa độ lệch ≤ 1 bin (%)'); ax.set_ylim(0, 100)
ax.legend(fontsize=6, frameon=False, ncol=3, loc='upper center', bbox_to_anchor=(0.5, 1.14), columnspacing=0.8)
clean(ax); fig.tight_layout(); fig.savefig(os.path.join(OUT, 'fig12_ntp_mtp.png')); plt.close(fig)

# ------------------------------------------------------------ 5. C3 by block class
CL = ['Gần (≤ 2 bin)\n44% khối', 'Trung bình (3–20)\n27% khối', 'Xa (> 20)\n29% khối']
ST = [88.8, 80.1, 11.9]; H2 = [87.5, 78.9, 17.4]
fig, ax = plt.subplots(figsize=(3.4, 2.0), dpi=300)
x = np.arange(3); w = 0.36
ax.bar(x - w / 2, ST, w * 0.92, color=BLUE, label='MTP gốc', zorder=2)
ax.bar(x + w / 2, H2, w * 0.92, color=ORANGE, label='Head C3 v2 (free)', zorder=2)
for xi, a, b in zip(x, ST, H2):
    ax.annotate(f'{b - a:+.1f}', (xi + w / 2, b), xytext=(0, 2), textcoords='offset points', ha='center',
                fontsize=6.3, color=INK)
ax.set_xticks(x); ax.set_xticklabels(CL, fontsize=6.3); ax.set_ylabel('mIoU (×100)'); ax.set_ylim(0, 100)
ax.legend(fontsize=6.3, frameon=False, loc='upper right', bbox_to_anchor=(1.0, 0.7))
clean(ax); fig.tight_layout(); fig.savefig(os.path.join(OUT, 'fig13_c3_class.png')); plt.close(fig)

# ------------------------------------------------------------ 6. C3b mechanism diagram
fig, ax = plt.subplots(figsize=(7.0, 2.3), dpi=300)
ax.set_xlim(0, 100); ax.set_ylim(0, 32); ax.axis('off')

def tok(x, y, t, fc='#ffffff', ec=INK, w=6.4, tc=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, 4, boxstyle='round,pad=0.15,rounding_size=0.6', fc=fc, ec=ec, lw=0.7))
    ax.text(x + w / 2, y + 2, t, ha='center', va='center', fontsize=6.3, color=tc)

def arrow(x0, y0, x1, y1, txt=None):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle='-|>', mutation_scale=7, lw=0.8, color=INK))
    if txt:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 + 1.2, txt, ha='center', fontsize=6, color=MUTED)

ax.text(0, 29.5, '① Lượt nháp MTP (mô hình gốc, cổng LoRA tắt)', fontsize=7, color=INK, weight='bold')
for i, t in enumerate(['t(n−1)', 'M', 'M', 'M', 'M', 'M']):
    tok(1 + i * 7, 22, t, fc='#eeeeee')
arrow(44, 24, 51, 24, '1 forward')
for i, t in enumerate(['<box>', "x1'", "y1'", "x2'", "y2'", '</box>']):
    tok(52 + i * 7, 22, t, fc='#d9e8fa' if 1 <= i <= 4 else '#ffffff', ec=BLUE if 1 <= i <= 4 else INK)
ax.text(95, 24, 'bản nháp:\ntọa độ đoán\nđộc lập', fontsize=5.8, color=MUTED, va='center')
ax.text(0, 15.5, '② Lượt tinh chỉnh C3b: đưa bản nháp ở ① vào lại (cổng LoRA bật, attention hai chiều trong khối)',
        fontsize=7, color=INK, weight='bold')
for i, t in enumerate(['t(n−1)', '<box>', "x1'", "y1'", "x2'", "y2'"]):
    tok(1 + i * 7, 7, t, fc='#d9e8fa' if i >= 2 else '#ffffff', ec=BLUE if i >= 2 else INK)
arrow(44, 9, 51, 9, '+1 forward')
for i, t in enumerate(['<box>', 'x1', 'y1', 'x2', 'y2', '</box>']):
    tok(52 + i * 7, 7, t, fc='#d4f1e6' if 1 <= i <= 4 else '#ffffff', ec=AQUA if 1 <= i <= 4 else INK)
ax.text(95, 9, 'box đã sửa:\nmỗi tọa độ\nthấy cả box', fontsize=5.8, color=MUTED, va='center')
ax.text(1, 1.5, 'Nhánh tự hồi quy, khối chữ và KV cache không đổi so với mô hình gốc; chỉ box nháp được sửa.',
        fontsize=6.3, color=MUTED)
fig.savefig(os.path.join(OUT, 'fig14_c3b.png'), bbox_inches='tight'); plt.close(fig)
print('done')
