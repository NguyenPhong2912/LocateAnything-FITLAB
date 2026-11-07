import os, sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
BLUE, AQUA, INK, MUTED = '#2a78d6', '#1baf7a', '#222222', '#666666'
plt.rcParams.update({'font.family': 'DejaVu Sans'})
fig, ax = plt.subplots(figsize=(3.4, 2.75), dpi=300)
ax.set_xlim(0, 60); ax.set_ylim(0, 50); ax.axis('off')
def tok(x, y, t, fc='#ffffff', ec=INK):
    ax.add_patch(FancyBboxPatch((x, y), 8.4, 4.2, boxstyle='round,pad=0.1,rounding_size=0.6', fc=fc, ec=ec, lw=0.6))
    ax.text(x + 4.2, y + 2.1, t, ha='center', va='center', fontsize=5.6, color=INK)
def row(y, toks, styles):
    for i, (t, st) in enumerate(zip(toks, styles)):
        fc, ec = {'n': ('#ffffff', INK), 'm': ('#eeeeee', INK), 'd': ('#d9e8fa', BLUE), 'r': ('#d4f1e6', AQUA)}[st]
        tok(1 + i * 9.6, y, t, fc, ec)
def down(y0, y1, txt):
    ax.add_patch(FancyArrowPatch((29.5, y0), (29.5, y1), arrowstyle='-|>', mutation_scale=6, lw=0.7, color=INK))
    ax.text(31, (y0 + y1) / 2, txt, fontsize=5.4, color=MUTED, va='center')
ax.text(0.5, 47.5, '① Lượt nháp MTP (mô hình gốc, LoRA tắt)', fontsize=6.4, weight='bold', color=INK)
row(41, ['t(n−1)', 'M', 'M', 'M', 'M', 'M'], 'nmmmmm')
down(40.5, 36.2, '1 forward: 4 tọa độ đoán độc lập')
row(31.5, ['<box>', "x1'", "y1'", "x2'", "y2'", '</box>'], 'nddddn')
ax.text(0.5, 26.5, '② Lượt tinh chỉnh C3b (LoRA bật)', fontsize=6.4, weight='bold', color=INK)
row(20, ['t(n−1)', '<box>', "x1'", "y1'", "x2'", "y2'"], 'nndddd')
down(19.5, 15.2, '+1 forward, attention hai chiều trong khối')
row(10.5, ['<box>', 'x1', 'y1', 'x2', 'y2', '</box>'], 'nrrrrn')
ax.text(0.5, 5.5, 'Mỗi tọa độ thấy cả box nháp và đọc lại ảnh qua 36 lớp.', fontsize=5.6, color=MUTED)
ax.text(0.5, 1.8, 'Nhánh tự hồi quy và KV cache giữ nguyên như mô hình gốc.', fontsize=5.6, color=MUTED)
fig.savefig(os.path.join(sys.argv[1], 'fig16_c3b_col.png'), bbox_inches='tight', pad_inches=0.02)
