# Figures for the reproduction-focused report.
# Run from the repo root: source env/fitlab.env; PYTHONPATH=src .venv312/bin/python "Đồ án/hinh/figs_repro.py" "Đồ án/hinh"
import json, os, sys, collections, statistics as st
from datetime import datetime
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle, FancyBboxPatch
from matplotlib.lines import Line2D
from PIL import Image
from la.data.registry import load_dataset
from la.parse import parse_answer

OUT = sys.argv[1]
R = 'runs/coder-2474802010304/'
BAL = R + '20261029-1923_p1_bal/'
CALIB = R + '20261027-1652_full_calib/'
SMOKE = R + '20261018-0003_smoke/'
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = '#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4'
INK, MUTED, GRID = '#222222', '#666666', '#dddddd'
MODES = ['fast', 'hybrid', 'slow']
MC = {'fast': AQUA, 'hybrid': BLUE, 'slow': ORANGE}
DS = ['SROIE', 'HierText', 'DocLayNet', 'Dense200', 'COCO']
PAPER = {'SROIE': (38.8, 39.3, 64.4), 'HierText': (28.8, 29.1, 43.2), 'DocLayNet': (67.2, 77.7, 80.4),
         'Dense200': (46.8, 61.3, 61.5), 'COCO': (52.2, 54.7, 55.1)}
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 7, 'axes.edgecolor': INK,
                     'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK,
                     'axes.linewidth': 0.6, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6})


def clean(ax, grid='y'):
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.5, zorder=0)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=300, bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)


def groups(run):
    G = collections.defaultdict(list)
    for g in json.load(open(run + 'metrics.json'))['groups']:
        G[(g['dataset'], g['mode'], g['greedy'])].append(g)
    return G


B = groups(BAL)
C = groups(CALIB)


def val(ds, mode, f, greedy=False, G=B):
    xs = [f(g) for g in G[(ds, mode, greedy)]]
    return 100 * st.mean(xs), (100 * st.stdev(xs) if len(xs) > 1 else 0.0)


miou = lambda g: g['compat']['f1_miou']

# ------------------------------------------------------------ r1 pipeline
fig, ax = plt.subplots(figsize=(3.45, 2.45))
ax.set_xlim(0, 100); ax.set_ylim(0, 72); ax.axis('off')


def box(x, y, w, h, text, ec=MUTED, fc='#f4f3f1', fs=4.9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.3,rounding_size=1.2', ec=ec, fc=fc, lw=0.9))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, color=INK, linespacing=1.15)


def arrow(x0, y0, x1, y1):
    ax.annotate('', (x1, y1), (x0, y0), arrowprops=dict(arrowstyle='-|>', color='#555555', lw=0.7, mutation_scale=6))


ax.text(50, 70, 'Trọng số NVIDIA gốc (chỉ đọc) + vá runtime cho Turing', ha='center', va='center', fontsize=6.3, color=INK)
box(1, 52, 20, 13, 'Ảnh gốc\n(COCO: cạnh\nngắn 840)')
box(25, 52, 17, 13, 'MoonViT\nSDPA 4-D\ntừng ảnh', ec=BLUE)
box(47, 52, 11, 13, 'MLP\nproj.', ec=BLUE)
box(64, 30, 35, 35, 'Qwen2.5-3B decoder\n\nfp16 · SDPA\nRoPE dùng chung\nlm_head: 6 hàng cuối', ec=BLUE, fs=5.1)
arrow(20.6, 58.5, 24.4, 58.5); arrow(42.6, 58.5, 46.4, 58.5); arrow(58.6, 58.5, 63.4, 58.5)
box(1, 33, 57, 10, 'Prompt theo template README')
arrow(58.6, 38, 63.4, 38)
box(1, 12, 30, 11, 'Slow (NTP)\n1 token / forward', ec=ORANGE)
box(35, 12, 30, 11, 'Fast (MTP)\n6 token / forward', ec=AQUA)
box(69, 12, 30, 11, 'Hybrid: MTP; block\nlưỡng lự → NTP', ec=BLUE)
for x in (16, 50, 84):
    arrow(81.5, 29.4, x, 23.6)
box(1, 0.5, 98, 6.5, 'parse <ref>/<box> → F1@IoU 0.5:0.95 · fallback · thời gian · VRAM', fs=5.0)
for x in (16, 50, 84):
    arrow(x, 11.4, x, 7.6)
save(fig, 'r1_pipeline.png')

# ------------------------------------------------------------ r2 ours vs paper (bars)
fig, ax = plt.subplots(figsize=(3.45, 1.95))
w = 0.26
for i, m in enumerate(MODES):
    xs = np.arange(len(DS)) + (i - 1) * w
    mu = [val(d, m, miou)[0] for d in DS]; sd = [val(d, m, miou)[1] for d in DS]
    ax.bar(xs, mu, w * 0.92, color=MC[m], label=f'{m} (ours)', zorder=2, yerr=sd,
           error_kw=dict(lw=0.6, capsize=1.2, ecolor=INK))
    for x, d in zip(xs, DS):
        ax.plot([x - w * 0.46, x + w * 0.46], [PAPER[d][i]] * 2, color=INK, lw=1.3, zorder=3, solid_capstyle='butt')
ax.set_xticks(range(len(DS))); ax.set_xticklabels(DS, fontsize=6)
ax.set_ylabel('F1@mIoU (×100)'); ax.set_ylim(0, 95)
h, l = ax.get_legend_handles_labels()
h.append(Line2D([], [], color=INK, lw=1.3)); l.append('paper (Bảng 12, H100)')
ax.legend(h, l, ncol=4, frameon=False, fontsize=5.6, loc='upper center', bbox_to_anchor=(0.5, 1.16),
          handlelength=1.2, columnspacing=0.8)
ax.annotate('COCO: tập con 50 ảnh\n≠ toàn bộ val2017', (4, 80), (2.95, 86), fontsize=5.2, color=MUTED, ha='center',
            arrowprops=dict(arrowstyle='-', color=MUTED, lw=0.5))
clean(ax)
save(fig, 'r2_vs_paper.png')

# ------------------------------------------------------------ r3 parity
fig, axs = plt.subplots(1, 2, figsize=(3.45, 1.85), gridspec_kw=dict(width_ratios=[1.05, 1]))
ax = axs[0]
mk = dict(zip(DS, ['o', 's', '^', 'D', 'v']))
ax.fill_between([20, 90], [17, 87], [23, 93], color=GRID, alpha=0.6, lw=0)
ax.plot([20, 90], [20, 90], color=MUTED, lw=0.6, ls='--')
for d in DS[:4]:
    for i, m in enumerate(MODES):
        ax.scatter(PAPER[d][i], val(d, m, miou)[0], s=16, marker=mk[d], color=MC[m], ec='white', lw=0.4, zorder=3)
ax.set_xlim(20, 90); ax.set_ylim(20, 100)
ax.set_xlabel('Paper F1@mIoU'); ax.set_ylabel('Tái hiện F1@mIoU')
ax.text(23, 95, 'vùng ±3 điểm', fontsize=5.5, color=MUTED)
clean(ax, grid=None)
ax.set_title('a', loc='left', fontweight='bold', fontsize=8)
hs = [Line2D([], [], marker=mk[d], ls='', color=MUTED, ms=3.5) for d in DS[:4]] + \
     [Line2D([], [], marker='s', ls='', color=MC[m], ms=3.5) for m in MODES]
ax.legend(hs, DS[:4] + MODES, fontsize=4.4, frameon=False, loc='upper left', ncol=2, handletextpad=0.05,
          columnspacing=0.2, handlelength=0.8, borderaxespad=0.1, bbox_to_anchor=(0.0, 0.93))
ax = axs[1]
y = np.arange(4)
for i, m in enumerate(MODES):
    dlt = [val(d, m, miou)[0] - PAPER[d][i] for d in DS[:4]]
    ax.barh(y + (i - 1) * 0.26, dlt, 0.24, color=MC[m], zorder=2)
ax.axvline(0, color=INK, lw=0.6)
ax.set_yticks(y); ax.set_yticklabels(DS[:4]); ax.invert_yaxis()
ax.set_xlabel('Chênh lệch (tái hiện − paper)'); ax.set_xlim(-6, 6)
clean(ax, grid='x')
ax.set_title('b', loc='left', fontweight='bold', fontsize=8)
fig.tight_layout(w_pad=0.6)
save(fig, 'r3_parity.png')

# ------------------------------------------------------------ r4 F1 vs IoU threshold
thr = ['0.5', '0.55', '0.6', '0.65', '0.7', '0.75', '0.8', '0.85', '0.9', '0.95']
fig, axs = plt.subplots(2, 3, figsize=(3.45, 2.5), sharex=True)
for ax, d in zip(axs.flat, DS):
    for m in MODES:
        gs = B[(d, m, False)]
        ys = [100 * st.mean(g['compat']['by_thr'][t]['F1'] for g in gs) for t in thr]
        ax.plot([float(t) for t in thr], ys, color=MC[m], lw=1.1, marker='o', ms=1.6)
    ax.set_title(d, fontsize=6.3, pad=2)
    ax.set_ylim(0, 100); ax.set_yticks([0, 50, 100]); ax.tick_params(labelsize=5.5, length=2)
    clean(ax)
ax = axs.flat[5]; ax.axis('off')
ax.legend([Line2D([], [], color=MC[m], lw=1.2, marker='o', ms=2) for m in MODES], MODES, frameon=False,
          loc='center', fontsize=6.3, title='mean 3 seed', title_fontsize=6)
for ax in axs[1]:
    ax.set_xlabel('Ngưỡng IoU', fontsize=6)
for ax in axs[:, 0]:
    ax.set_ylabel('F1 (×100)', fontsize=6)
axs[0, 2].tick_params(labelbottom=True)
axs[0, 2].set_xticks([0.5, 0.7, 0.9])
fig.tight_layout(h_pad=0.5, w_pad=0.4)
save(fig, 'r4_iou_curves.png')

# ------------------------------------------------------------ r5 speed
fig, axs = plt.subplots(1, 2, figsize=(3.45, 1.7))
ax = axs[0]
x = np.arange(len(DS))
for i, m in enumerate(['fast', 'hybrid']):
    sp = [C[(d, m, False)][0]['timing']['speedup_vs_slow'] for d in DS]
    ax.bar(x + (i - 0.5) * 0.36, sp, 0.34, color=MC[m], label=m, zorder=2)
ax.axhline(1, color=ORANGE, lw=0.8, ls='--')
for i, (m, p) in enumerate([('fast', 15.3 / 4.3), ('hybrid', 12.7 / 4.3)]):
    ax.plot([4 + (i - 0.5) * 0.36 - 0.17, 4 + (i - 0.5) * 0.36 + 0.17], [p, p], color=INK, lw=1.2)
ax.set_xticks(x); ax.set_xticklabels(['SROIE', 'HierT', 'DocL', 'D200', 'COCO'], fontsize=5.2)
ax.set_ylabel('Tăng tốc so với slow (×)')
h, l = ax.get_legend_handles_labels(); h.append(Line2D([], [], color=INK, lw=1.2)); l.append('paper (COCO)')
ax.legend(h, l, frameon=False, fontsize=5.2, loc='upper right', handlelength=1, borderaxespad=0.1)
ax.set_ylim(0, 5.2)
clean(ax); ax.set_title('a', loc='left', fontweight='bold', fontsize=8)
ax = axs[1]
for i, m in enumerate(MODES):
    tpf = [B[(d, m, False)][0]['decode']['tokens_per_forward'] for d in DS]
    ax.bar(x + (i - 1) * 0.27, tpf, 0.25, color=MC[m], label=m, zorder=2)
ax.set_xticks(x); ax.set_xticklabels(['SROIE', 'HierT', 'DocL', 'D200', 'COCO'], fontsize=5.2)
ax.set_ylabel('Token / forward'); ax.set_ylim(0, 6.5)
ax.axhline(6, color=MUTED, lw=0.5, ls=':')
ax.text(-0.4, 6.1, 'trần = 6 (1 block)', fontsize=5, color=MUTED)
clean(ax); ax.set_title('b', loc='left', fontweight='bold', fontsize=8)
fig.tight_layout(w_pad=0.8)
save(fig, 'r5_speed.png')

# ------------------------------------------------------------ r6 fallback vs gap closed
fig, ax = plt.subplots(figsize=(3.45, 1.75))
for d in DS:
    f = val(d, 'fast', miou)[0]; h = val(d, 'hybrid', miou)[0]; s = val(d, 'slow', miou)[0]
    fb = 100 * st.mean(g['decode']['fallback_rate'] for g in B[(d, 'hybrid', False)])
    gap = s - f
    closed = 100 * (h - f) / gap if abs(gap) > 2 else None
    if closed is None:
        ax.scatter(fb, 100, s=22, marker='o', fc='white', ec=MUTED, lw=0.8, zorder=3)
        ax.annotate(f'{d}\n(|slow−fast| < 2)', (fb, 100), (fb - 6, 104), fontsize=5.3, color=MUTED, ha='center',
                    arrowprops=dict(arrowstyle='-', color=MUTED, lw=0.4))
        continue
    col = ORANGE if d in ('SROIE', 'HierText') else BLUE
    ax.scatter(fb, closed, s=10 + 1.1 * gap, color=col, ec='white', lw=0.5, zorder=3)
    off = {'SROIE': (5, 14), 'HierText': (-1, 22), 'DocLayNet': (-4, -30), 'Dense200': (1, -30)}[d]
    ax.annotate(f'{d}\nkhoảng cách {gap:.0f}', (fb, closed), (fb + off[0], closed + off[1]), fontsize=5.3,
                color=INK, ha='center', arrowprops=dict(arrowstyle='-', color=MUTED, lw=0.4))
ax.set_xlabel('Tỉ lệ block rơi về AR trong hybrid (%)'); ax.set_ylabel('% khoảng cách fast→slow\nhybrid lấy lại được')
ax.set_xlim(0, 32); ax.set_ylim(-15, 125); ax.axhline(0, color=MUTED, lw=0.5); ax.axhline(100, color=MUTED, lw=0.5, ls=':')
ax.legend([Line2D([], [], marker='o', ls='', color=ORANGE, ms=4), Line2D([], [], marker='o', ls='', color=BLUE, ms=4)],
          ['OCR (block text không bao giờ fallback)', 'Box / layout'], frameon=False, fontsize=5.4, loc='center', bbox_to_anchor=(0.5, 0.45))
clean(ax, grid=None)
save(fig, 'r6_fallback.png')

# ------------------------------------------------------------ r7 VRAM
cal = json.load(open(SMOKE + 'calibration.json'))
fig, axs = plt.subplots(1, 2, figsize=(3.45, 1.7), gridspec_kw=dict(width_ratios=[1.15, 1]))
ax = axs[0]
labels = ['fp32\ngốc', 'fp16\nchưa vá', 'fp16\n+ vá', 'Offload\n(17/36 lớp)']
vals = [14.7, 10.2, 7.4, 4.2]
cols = [MUTED, YELLOW, BLUE, AQUA]
ax.bar(range(4), vals, 0.6, color=cols, zorder=2)
for i, v in enumerate(vals):
    ax.text(i, v + 0.4, f'{v:.1f}', ha='center', fontsize=5.8)
ax.axhline(24, color=ORANGE, lw=0.8, ls='--'); ax.text(3.4, 22.3, 'RTX 6000: 24 GB', color=ORANGE, fontsize=5.3, ha='right')
ax.set_xticks(range(4)); ax.set_xticklabels(labels, fontsize=5.4)
ax.set_ylabel('VRAM đỉnh (GB)'); ax.set_ylim(0, 26)
clean(ax); ax.set_title('a', loc='left', fontweight='bold', fontsize=8)
ax = axs[1]
pts = []
for line in open(CALIB + 'preds.jsonl'):
    r = json.loads(line)
    v = (r.get('vram') or {}).get('peak_alloc_mb')
    if v and r.get('n_visual_tokens'):
        pts.append((r['n_visual_tokens'], v / 1024, r['dataset']))
dc = dict(zip(DS, [ORANGE, MAGENTA, BLUE, AQUA, YELLOW]))
for d in DS:
    p = [q for q in pts if q[2] == d]
    ax.scatter([q[0] / 1000 for q in p], [q[1] for q in p], s=3, color=dc[d], label=d, alpha=0.7, lw=0)
ax.set_xlabel('Số token thị giác (nghìn)'); ax.set_ylabel('VRAM đỉnh (GB)')
ax.set_ylim(6.5, 8.2); ax.text(0.98, 0.04, 'thường trú, GPU rảnh', transform=ax.transAxes, ha='right', fontsize=5, color=MUTED)
ax.legend(frameon=False, fontsize=4.8, markerscale=2, loc='upper left', handletextpad=0.1, borderaxespad=0.1)
clean(ax); ax.set_title('b', loc='left', fontweight='bold', fontsize=8)
fig.tight_layout(w_pad=0.8)
save(fig, 'r7_vram.png')


# ------------------------------------------------------------ r8 per-image F1 fast vs slow (greedy)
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
    return ok, (2 * tp / (len(pred) + len(gt)) if (pred or gt) else 1.0)


P = collections.defaultdict(dict)
for line in open(BAL + 'preds.jsonl'):
    r = json.loads(line)
    if not r['greedy']:
        continue
    w, h = r['image_wh']
    items = parse_answer(r['raw_answer'], w, h).items
    P[(r['dataset'], r['mode'])][r['sample_id']] = [it.xyxy for it in items if it.kind == 'box' and it.xyxy]
SAMPLES = {d: {s.sample_id: s for s in load_dataset(d, 'bal')} for d in DS}
GT = {d: {k: [g.xyxy for g in s.gt if g.kind == 'box' and not g.ignore] for k, s in SAMPLES[d].items()} for d in DS}

fig, axs = plt.subplots(1, 2, figsize=(3.45, 1.85))
for ax, (a, b, ttl) in zip(axs, [('fast', 'slow', 'a'), ('hybrid', 'slow', 'b')]):
    ax.plot([0, 100], [0, 100], color=MUTED, lw=0.6, ls='--')
    for d in DS:
        xs, ys = [], []
        for sid, gt in GT[d].items():
            if sid in P[(d, a)] and sid in P[(d, b)]:
                xs.append(100 * match(P[(d, b)][sid], gt)[1]); ys.append(100 * match(P[(d, a)][sid], gt)[1])
        ax.scatter(xs, ys, s=4, color=dc[d], alpha=0.75, lw=0, label=d)
    ax.set_xlim(0, 102); ax.set_ylim(0, 102)
    ax.set_xlabel('F1@0.5 slow / ảnh'); ax.set_ylabel(f'F1@0.5 {a} / ảnh')
    clean(ax, grid=None); ax.set_title(ttl, loc='left', fontweight='bold', fontsize=8)
axs[0].legend(frameon=False, fontsize=4.8, markerscale=2.2, loc='upper left', handletextpad=0.1, borderaxespad=0.1)
fig.tight_layout(w_pad=0.8)
save(fig, 'r8_perimage.png')

# ------------------------------------------------------------ r9 run timeline
T = lambda s: datetime.strptime('2026-' + s, '%Y-%m-%d %H:%M')
rows = [
    ('P0 smoke (offload)', [('10-17 10:56', '10-17 11:20', AQUA)]),
    ('P1 mini (offload)', [('10-17 15:25', '10-17 17:57', AQUA)]),
    ('P0 smoke (thường trú)', [('10-18 00:03', '10-18 00:16', BLUE)]),
    ('P1 dev a+b', [('10-18 00:20', '10-18 01:55', BLUE), ('10-18 03:00', '10-20 00:08', AQUA),
                    ('10-20 11:02', '10-20 19:17', AQUA), ('10-25 16:16', '10-26 16:42', BLUE)]),
    ('Hiệu chỉnh tốc độ', [('10-27 16:52', '10-27 17:09', BLUE)]),
    ('Full-set (chờ VRAM)', [('10-28 13:27', '10-28 14:38', GRID)]),
    ('P1 bal (chính)', [('10-29 19:23', '10-30 03:51', BLUE)]),
]
fig, ax = plt.subplots(figsize=(3.45, 1.75))
for i, (name, segs) in enumerate(rows):
    for a, b, c in segs:
        ax.barh(i, max(0.15, mdates.date2num(T(b)) - mdates.date2num(T(a))), left=mdates.date2num(T(a)), height=0.55,
                color=c, ec=INK if c == GRID else 'none', lw=0.4, zorder=2)
resets = ['10-18 01:55', '10-20 00:08', '10-20 19:17', '10-28 14:38']
for r in resets:
    ax.axvline(mdates.date2num(T(r)), color=ORANGE, lw=0.6, ls=':', zorder=1)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows], fontsize=5.6); ax.invert_yaxis()
ax.xaxis.set_major_locator(mdates.DayLocator(interval=2)); ax.xaxis.set_major_formatter(mdates.DateFormatter('%d/%m'))
ax.tick_params(axis='x', labelsize=5.6)
ax.legend([Rectangle((0, 0), 1, 1, color=BLUE), Rectangle((0, 0), 1, 1, color=AQUA),
           Line2D([], [], color=ORANGE, ls=':', lw=0.8)],
          ['GPU thường trú', 'offload một phần', 'container reset / job chết'],
          frameon=False, fontsize=5.2, loc='lower left', ncol=1)
clean(ax, grid='x')
save(fig, 'r9_timeline.png')

# ------------------------------------------------------------ r10 qualitative stock fast / hybrid / slow
fig, axes = plt.subplots(2, 3, figsize=(3.45, 3.0), gridspec_kw=dict(height_ratios=[1.6, 0.75]))
for row, (d, lo, hi) in zip(axes, [('SROIE', 25, 60), ('Dense200', 15, 60)]):
    best = None
    for sid, gt in GT[d].items():
        if not (lo <= len(gt) <= hi) or any(sid not in P[(d, m)] for m in MODES) or len(P[(d, 'fast')][sid]) > 1.3 * len(gt):
            continue
        f = match(P[(d, 'fast')][sid], gt)[1]; s = match(P[(d, 'slow')][sid], gt)[1]
        if best is None or s - f > best[0]:
            best = (s - f, sid)
    sid = best[1]; s = SAMPLES[d][sid]; gt = GT[d][sid]
    im = Image.open(s.image_path).convert('RGB')
    for ax, m in zip(row, MODES):
        pred = P[(d, m)][sid]; ok, f1 = match(pred, gt)
        ax.imshow(im); ax.set_xticks([]); ax.set_yticks([])
        y0 = min(b[1] for b in gt); y1 = max(b[3] for b in gt); pad = 0.03 * im.size[1]
        ax.set_ylim(min(im.size[1], y1 + pad), max(0, y0 - pad))
        for sp in ax.spines.values():
            sp.set_color(GRID)
        for b, good in zip(pred, ok):
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False,
                                   ec=BLUE if good else ORANGE, lw=0.5 if good else 0.7))
        ax.set_title(f'{d} {m}\n{len(pred)}/{len(gt)} box, F1@0.5={100 * f1:.0f}', fontsize=5.8, color=INK, pad=2)
    print('qual', d, sid)
h = [Rectangle((0, 0), 1, 1, fill=False, ec=c, lw=1.2) for c in (BLUE, ORANGE)]
fig.legend(h, ['Box đúng (IoU ≥ 0.5)', 'Box sai / thừa'], loc='lower center', ncol=2, frameon=False, fontsize=6)
fig.tight_layout(rect=(0, 0.03, 1, 1), w_pad=0.3, h_pad=0.8)
save(fig, 'r10_qual.png')
print('done')
