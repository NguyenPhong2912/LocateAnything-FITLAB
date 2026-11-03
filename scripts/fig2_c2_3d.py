#!/usr/bin/env python
"""Fig. 2 of the C2 report as 3D (isometric) blocks with real example images.

Writes <out>.svg (standalone, images embedded) and <out>.drawio (one cube + one embedded SVG
illustration + one label per stage, native draw.io connectors), from the same stage list.

    .venv312/bin/python scripts/fig2_c2_3d.py --out "Đồ án /hinh/fig2_c2_3d"

Images: one official-train example per dataset (pseudo-label boxes from
cache/c2/pseudo_ocr_v1.jsonl drawn on the SROIE receipt); numbers: real held-out F1 of
c2_ocr_s1 and the paired bal fast F1 of p1_bal / c2_ocr_s0 / c2_ocr_gt_s0 (seed 0-2 mean).
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import os
import re

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DS = os.path.join(ROOT, "datasets")
IMAGES = {
    "SROIE": f"{DS}/SROIE/official/images/X51005719883.jpg",
    "HierText": f"{DS}/HierText/official/train/3558e1e497912a9d.jpg",
    "DocLayNet": f"{DS}/DocLayNet/official/images/"
                 "3e1dae6302a6ec65f39513f892309bcee128bf4eea25d49a57235d75177c644e.png",
    "Dense200": f"{DS}/Dense200/dense200/1.Group-A-at-feeder (1).jpg",
    "COCO": f"{DS}/COCO/official/train2017/000000004844.jpg",
}
PSEUDO = os.path.join(ROOT, "cache/c2/pseudo_ocr_v1.jsonl")
SROIE_ID = "official:X51005719883"
# held-out generation F1@mIoU of c2_ocr_s1 (epochs with a generation eval)
HELDOUT = [(1, 59.0), (3, 59.6), (5, 61.6), (7, 60.1)]
# bal, fast, seeds 0-2 mean, F1@mIoU x100: stock (p1_bal), C2 pseudo s0, C2 GT s0
PAIRED = {"SROIE": (38.1, 41.6, 61.5), "DocLayNet": (67.1, 73.3, 70.3), "COCO": (77.7, 70.8, 72.7)}

FONT = "Roboto, 'Noto Sans', 'Segoe UI', Arial, sans-serif"
SERIF = "'Times New Roman', 'Liberation Serif', 'Noto Serif', Georgia, serif"
IW, IH = 262, 160                              # illustration viewBox
# academic flat 3D: shallow blocks on a tray per stage group
W_BOX, DX, DY = 232, 12, -10                   # block front width, block depth (to top-right)
INSET = 10                                     # illustration panel inset on the front face
PANEL_W = W_BOX - 2 * INSET
PANEL_H = round(IH * PANEL_W / IW) + 8
H_BOX = INSET + PANEL_H + 88                   # panel + caption
GAP = 46                                       # between blocks in a tray
T_PAD, T_HEAD, T_BOT, T_DX, T_DY, T_THICK = 24, 50, 22, 18, -14, 10
TRAY_GAP, MARGIN = 66, 28


# ---------------------------------------------------------------- images

def _thumb(path: str, max_side: int, boxes=None, crop=None) -> str:
    im = Image.open(path).convert("RGB")
    if crop:
        w, h = im.size
        im = im.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    if boxes:
        d = ImageDraw.Draw(im)
        w, h = im.size
        lw = max(2, round(max(w, h) / 220))
        for (x1, y1, x2, y2) in boxes:
            d.rectangle([x1 / 1000 * w, y1 / 1000 * h, x2 / 1000 * w, y2 / 1000 * h],
                        outline=(22, 163, 74), width=lw)
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def sroie_pseudo_boxes() -> list[tuple[int, int, int, int]]:
    for line in open(PSEUDO):
        r = json.loads(line)
        if r["sample_id"] == SROIE_ID and r["valid"]:
            return [tuple(int(v) for v in m)
                    for m in re.findall(r"<box><(-?\d+)><(-?\d+)><(-?\d+)><(-?\d+)></box>",
                                        r["answer_text"])]
    raise SystemExit(f"no valid pseudo label for {SROIE_ID}")


def load_images() -> dict[str, str]:
    t = {k: _thumb(p, 360) for k, p in IMAGES.items()}
    t["SROIE_tall"] = _thumb(IMAGES["SROIE"], 420)
    t["SROIE_pseudo"] = _thumb(IMAGES["SROIE"], 520, boxes=sroie_pseudo_boxes())
    return t


# ---------------------------------------------------------------- illustration helpers

def esc(s: str) -> str:
    return html.escape(s, quote=True)


def text(x, y, s, size=11, fill="#0f172a", weight="normal", anchor="middle", family=FONT,
         extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{esc(family)}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(s)}</text>')


def img(x, y, w, h, href, clip_r=6, uid="", stroke="#cbd5e1"):
    cid = f"c{uid}"
    return (f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{clip_r}"/></clipPath>'
            f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{href}" '
            f'preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{clip_r}" fill="none" '
            f'stroke="{stroke}" stroke-width="1"/>')


def pill(x, y, s, fill, color="#fff", size=9.5, h=15, pad=6):
    w = len(s) * size * 0.58 + 2 * pad
    return (f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{h}" rx="{h / 2}" fill="{fill}"/>'
            + text(x + w / 2, y + h * 0.72, s, size, color, "bold")), w


def arrow(x1, y1, x2, y2, color="#475569", w=2.2):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w}" '
            f'marker-end="url(#ah)"/>')


ARROW_DEF = ('<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" '
             'markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
             'fill="#475569"/></marker></defs>')


# ---------------------------------------------------------------- illustrations (262 x 160)

def ill_data(T, u):
    out, cells = [], [("SROIE", 0, 0), ("HierText", 1, 0), ("DocLayNet", 0, 1), ("COCO", 1, 1)]
    for name, cx, cy in cells:
        x, y = 6 + cx * 127, 6 + cy * 77
        out.append(img(x, y, 123, 72, T[name], uid=f"{u}{name}"))
        p, _ = pill(x + 4, y + 53, name, "#0f172aCC")
        out.append(p)
    return "".join(out)


def ill_teacher(T, u):
    out = [ARROW_DEF, img(6, 10, 62, 140, T["SROIE_tall"], uid=f"{u}r")]
    out.append(arrow(72, 80, 90, 80))
    # model: three stacked layers
    for i in range(3):
        y = 38 + i * 26
        out.append(f'<rect x="94" y="{y}" width="64" height="20" rx="4" fill="#9a3412" '
                   f'opacity="{0.55 + 0.2 * i}"/>')
    out.append(text(126, 30, "LocateAnything", 9, "#7c2d12", "bold"))
    out.append(text(126, 130, "3B · đóng băng", 9, "#7c2d12"))
    out.append(arrow(162, 80, 178, 80))
    toks = ["<ref>", "TOTAL", "</ref>", "<box>", "<98>", "…"]
    for i, tk in enumerate(toks):
        y = 8 + i * 25
        out.append(f'<rect x="182" y="{y}" width="72" height="19" rx="4" fill="#fff7ed" '
                   f'stroke="#ea580c" stroke-width="1.2"/>')
        out.append(text(218, y + 13.5, tk, 10, "#9a3412", "bold",
                        family="'Roboto Mono', 'DejaVu Sans Mono', monospace"))
        if i < len(toks) - 1:
            out.append(f'<line x1="218" y1="{y + 19}" x2="218" y2="{y + 25}" stroke="#ea580c" '
                       f'stroke-width="1.4"/>')
    return "".join(out)


def ill_pseudo(T, u):
    out = [img(6, 6, 112, 148, T["SROIE_pseudo"], uid=f"{u}p")]
    ok = ('<rect x="128" y="12" width="128" height="62" rx="8" fill="#dcfce7" stroke="#16a34a" '
          'stroke-width="1.4"/>'
          '<circle cx="146" cy="32" r="10" fill="#16a34a"/>'
          '<path d="M141,32 l4,4 l7,-8" stroke="#fff" stroke-width="2.4" fill="none"/>'
          + text(200, 37, "795 / 800", 15, "#14532d", "bold")
          + text(192, 62, "câu trả lời hợp lệ", 10, "#166534"))
    bad = ('<rect x="128" y="86" width="128" height="62" rx="8" fill="#fee2e2" stroke="#dc2626" '
           'stroke-width="1.4"/>'
           '<circle cx="146" cy="106" r="10" fill="#dc2626"/>'
           '<path d="M141,101 l10,10 M151,101 l-10,10" stroke="#fff" stroke-width="2.4"/>'
           + text(200, 111, "loại 5", 15, "#7f1d1d", "bold")
           + text(192, 128, "sai cú pháp /", 10, "#991b1b")
           + text(192, 141, "thiếu <|im_end|>", 10, "#991b1b"))
    return "".join(out) + ok + bad


def ill_mask(T, u):
    n, c, out = 8, 12, []
    blocks = [0, 0, 0, 1, 1, 1, 2, 2]       # 3-token blocks for the drawing (real: 6)
    for k, (x0, title, sees) in enumerate([
            (14, "NTP: nhân quả", lambda i, j: j <= i),
            (140, "MTP: theo block", lambda i, j: j < 3 * blocks[i] or j == i)]):
        for i in range(n):
            for j in range(n):
                on = sees(i, j)
                fill = ("#047857" if k == 0 else "#059669") if on else "#e2e8f0"
                if k == 1 and on and j == i and j >= 3 * blocks[i]:
                    fill = "#f59e0b"
                out.append(f'<rect x="{x0 + j * c}" y="{8 + i * c}" width="{c - 1.5}" '
                           f'height="{c - 1.5}" rx="1.5" fill="{fill}"/>')
        out.append(text(x0 + n * c / 2, 116, title, 10.5, "#064e3b", "bold"))
    out.append(text(131, 52, "+", 22, "#064e3b", "bold"))
    out.append('<rect x="22" y="128" width="218" height="26" rx="6" fill="#ecfdf5" '
               'stroke="#059669" stroke-width="1.2"/>')
    out.append(text(131, 146, "L = L_ntp + w · L_mtp   (một forward)", 11.5, "#064e3b", "bold"))
    return "".join(out)


def ill_lora(T, u):
    out = []
    out.append('<rect x="12" y="14" width="92" height="92" rx="6" fill="#cbd5e1" stroke="#64748b"/>')
    for i in range(1, 6):
        out.append(f'<line x1="12" y1="{14 + i * 15.3:.1f}" x2="104" y2="{14 + i * 15.3:.1f}" '
                   f'stroke="#94a3b8" stroke-width="0.8"/>')
    out.append(text(58, 58, "W", 22, "#334155", "bold"))
    out.append(text(58, 78, "đóng băng", 9.5, "#334155"))
    # lock
    out.append('<rect x="84" y="20" width="14" height="11" rx="2" fill="#334155"/>'
               '<path d="M87,20 v-3 a4,4 0 0 1 8,0 v3" stroke="#334155" stroke-width="1.8" fill="none"/>')
    out.append(text(116, 66, "+", 22, "#1e3a8a", "bold"))
    out.append('<rect x="130" y="14" width="16" height="92" rx="3" fill="#1d4ed8"/>')
    out.append(text(138, 120, "B", 12, "#1e3a8a", "bold"))
    out.append('<rect x="154" y="14" width="92" height="16" rx="3" fill="#3b82f6"/>')
    out.append(text(200, 46, "A", 12, "#1e3a8a", "bold"))
    out.append(text(200, 74, "r = 16", 14, "#1e3a8a", "bold"))
    out.append(text(200, 92, "29.9M tham số train", 9.5, "#1e40af"))
    x = 14
    for s in ["q", "k", "v", "o", "gate", "up", "down"]:
        p, w = pill(x, 134, s, "#1e40af", size=9.5, h=17, pad=5)
        out.append(p)
        x += w + 4
    return "".join(out)


def ill_select(T, u):
    x0, y0, w, h = 30, 14, 214, 96
    lo, hi = 58.0, 62.5
    sx = lambda e: x0 + e / 8 * w
    sy = lambda v: y0 + h - (v - lo) / (hi - lo) * h
    out = [f'<line x1="{x0}" y1="{y0 + h}" x2="{x0 + w}" y2="{y0 + h}" stroke="#64748b"/>',
           f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y0 + h}" stroke="#64748b"/>']
    for v in (59, 61):
        out.append(f'<line x1="{x0}" y1="{sy(v):.1f}" x2="{x0 + w}" y2="{sy(v):.1f}" '
                   f'stroke="#e2e8f0"/>')
        out.append(text(x0 - 4, sy(v) + 3, str(v), 8.5, "#64748b", anchor="end"))
    pts = " ".join(f"{sx(e):.1f},{sy(v):.1f}" for e, v in HELDOUT)
    out.append(f'<polyline points="{pts}" fill="none" stroke="#6d28d9" stroke-width="2.4"/>')
    for e, v in HELDOUT:
        best = v == max(b for _, b in HELDOUT)
        out.append(f'<circle cx="{sx(e):.1f}" cy="{sy(v):.1f}" r="{6 if best else 3.6}" '
                   f'fill="{"#f59e0b" if best else "#6d28d9"}" stroke="#fff" stroke-width="1.5"/>')
        out.append(text(sx(e), y0 + h + 12, f"ep{e}", 8.5, "#64748b"))
        if best:
            out.append(text(sx(e), sy(v) - 10, f"best {v}", 10, "#92400e", "bold"))
    out.append(text(x0 + 4, y0 - 2, "F1 held-out", 8.5, "#64748b", anchor="start"))
    out.append('<rect x="20" y="130" width="226" height="24" rx="6" fill="#ede9fe" '
               'stroke="#7c3aed" stroke-width="1.2"/>')
    out.append('<path d="M34,134 l8,3 v6 c0,5 -4,8 -8,9 c-4,-1 -8,-4 -8,-9 v-6 z" fill="#6d28d9"/>')
    out.append(text(140, 146, "v2: chặn lặp + COCO ≥ gốc − 1", 10.5, "#4c1d95", "bold"))
    return "".join(out)


def ill_eval(T, u):
    out = []
    names = ["SROIE", "HierText", "DocLayNet", "Dense200", "COCO"]
    for i, n in enumerate(names):
        x = 6 + i * 51
        out.append(img(x, 8, 47, 62, T[n], clip_r=5, uid=f"{u}{i}"))
        out.append(text(x + 23.5, 82, n, 8.5, "#312e81", "bold"))
    out.append(text(131, 98, "5 tập × 50 ảnh (bal)", 11, "#312e81", "bold"))
    x = 10
    for s, f in [("fast", "#4338ca"), ("hybrid", "#4f46e5"), ("slow", "#6366f1")]:
        p, w = pill(x, 108, s, f, size=10, h=19, pad=6)
        out.append(p)
        x += w + 5
    p, _ = pill(x + 2, 108, "seed 0–2 + greedy", "#e0e7ff", "#312e81", 9.5, 19, 5)
    out.append(p)
    out.append(text(131, 148, "F1 @ IoU 0.5 · 0.95 · mIoU", 10.5, "#3730a3"))
    return "".join(out)


def ill_compare(T, u):
    x0, y0, h = 34, 10, 104
    sy = lambda v: y0 + h - v / 100 * h
    cols = [("Gốc", "#94a3b8"), ("C2 nhãn giả", "#1d4ed8"), ("Nhãn thật", "#f59e0b")]
    out = [f'<line x1="{x0}" y1="{y0 + h}" x2="256" y2="{y0 + h}" stroke="#64748b"/>']
    for v in (25, 50, 75):
        out.append(f'<line x1="{x0}" y1="{sy(v):.1f}" x2="256" y2="{sy(v):.1f}" stroke="#e2e8f0"/>')
        out.append(text(x0 - 4, sy(v) + 3, str(v), 8.5, "#64748b", anchor="end"))
    for gi, (ds, vals) in enumerate(PAIRED.items()):
        gx = x0 + 8 + gi * 74
        for k, v in enumerate(vals):
            bx = gx + k * 20
            out.append(f'<rect x="{bx}" y="{sy(v):.1f}" width="17" height="{y0 + h - sy(v):.1f}" '
                       f'rx="2" fill="{cols[k][1]}"/>')
            out.append(text(bx + 8.5, sy(v) - 3, f"{v:.0f}", 8, "#334155"))
        out.append(text(gx + 28, y0 + h + 12, ds, 9.5, "#1e293b", "bold"))
    x = 30
    for name, c in cols:
        out.append(f'<rect x="{x}" y="141" width="10" height="10" rx="2" fill="{c}"/>')
        out.append(text(x + 14, 150, name, 9.5, "#334155", anchor="start"))
        x += len(name) * 5.6 + 30
    return "".join(out)


# ---------------------------------------------------------------- stages

STAGES = [  # key, title, lines, illustration
    ("data", "Ảnh train", ["4 tập chính thức,", "lọc trùng với tập eval"], ill_data),
    ("teacher", "Thầy = chính model", ["slow, greedy (AR)"], ill_teacher),
    ("pseudo", "Nhãn giả", ["loại câu trả lời lỗi"], ill_pseudo),
    ("mask", "Mask kép NTP + MTP", ["L_ntp + w·L_mtp,", "cùng một forward"], ill_mask),
    ("lora", "LoRA r = 16", ["attn + MLP, fp16 AMP,", "lr 1e-4"], ill_lora),
    ("select", "Chọn checkpoint", ["F1 held-out (v1)", "+ chặn lặp / COCO (v2)"], ill_select),
    ("eval", "Eval tập bal", ["3 mode × seed 0–2", "+ greedy"], ill_eval),
    ("compare", "So sánh cặp với gốc", ["cùng ảnh, cùng seed;", "đối chứng: nhãn thật"], ill_compare),
]
# stage groups: label, member stages, deep muted colour
GROUPS = [("A", "Dữ liệu & nhãn giả", [0, 1, 2], "#8a4b2f"),
          ("B", "Huấn luyện", [3, 4, 5], "#1f5f5b"),
          ("C", "Đánh giá", [6, 7], "#1f3a5f")]


def shade(hex_color: str, f: float) -> str:
    """f > 0 lightens towards white, f < 0 darkens towards black."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    t = 255 if f > 0 else 0
    f = abs(f)
    return "#%02x%02x%02x" % tuple(round(c + (t - c) * f) for c in (r, g, b))


def colour_of(i: int) -> str:
    for _, _, members, col in GROUPS:
        if i in members:
            return shade(col, 0.10 * members.index(i))   # slight steps inside a group
    raise KeyError(i)


def layout():
    """Block positions (front face top-left), trays (x, y, w, h), canvas size."""
    pos, trays = {}, []
    x = MARGIN
    ty = MARGIN - T_DY
    th = T_HEAD + H_BOX + T_BOT
    for _, _, members, _ in GROUPS:
        tw = 2 * T_PAD + len(members) * W_BOX + (len(members) - 1) * GAP + DX
        for k, i in enumerate(members):
            pos[i] = (x + T_PAD + k * (W_BOX + GAP), ty + T_HEAD)
        trays.append((x, ty, tw, th))
        x += tw + T_DX + TRAY_GAP
    width = x - TRAY_GAP + MARGIN
    height = ty + th + T_THICK + MARGIN
    return [pos[i] for i in range(len(STAGES))], trays, width, height


def illustration_svg(i: int, T) -> str:
    """Standalone SVG of one stage's illustration (also the draw.io image)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {IW} {IH}" '
            f'width="{IW}" height="{IH}">{STAGES[i][3](T, f"s{i}")}</svg>')


def box3d(x, y, w, h, dx, dy, front, top, side, stroke, sw=1.0, extra=""):
    t = f"{x},{y} {x + dx},{y + dy} {x + w + dx},{y + dy} {x + w},{y}"
    r = f"{x + w},{y} {x + w + dx},{y + dy} {x + w + dx},{y + h + dy} {x + w},{y + h}"
    return (f'<g {extra}><polygon points="{t}" fill="{top}" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linejoin="round"/>'
            f'<polygon points="{r}" fill="{side}" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linejoin="round"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{front}" stroke="{stroke}" '
            f'stroke-width="{sw}"/></g>')


# ---------------------------------------------------------------- SVG

def build_svg(T) -> str:
    pos, trays, W, H = layout()
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" '
           f'width="{W:.0f}" height="{H:.0f}">',
           '<defs>'
           '<filter id="sh" x="-10%" y="-10%" width="130%" height="140%">'
           '<feDropShadow dx="2" dy="4" stdDeviation="3" flood-color="#1e293b" flood-opacity="0.18"/>'
           '</filter>'
           '<marker id="ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" '
           'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#3f3f46"/></marker>'
           '</defs>',
           f'<rect width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>']
    # trays: a thin slab per group, header label in small caps
    for (letter, name, members, col), (x, y, w, h) in zip(GROUPS, trays):
        out.append(box3d(x, y, w, h, T_DX, T_DY, shade(col, 0.93), shade(col, 0.86),
                         shade(col, 0.78), shade(col, 0.55), 1.0))
        out.append(f'<rect x="{x}" y="{y + h}" width="{w}" height="{T_THICK}" fill="{shade(col, 0.7)}" '
                   f'stroke="{shade(col, 0.55)}" stroke-width="1"/>')
        out.append(f'<polygon points="{x + w},{y + h} {x + w + T_DX},{y + h + T_DY} '
                   f'{x + w + T_DX},{y + h + T_DY + T_THICK} {x + w},{y + h + T_THICK}" '
                   f'fill="{shade(col, 0.62)}" stroke="{shade(col, 0.55)}" stroke-width="1"/>')
        out.append(f'<rect x="{x + T_PAD}" y="{y + 14}" width="26" height="22" rx="3" fill="{col}"/>')
        out.append(text(x + T_PAD + 13, y + 30.5, letter, 15, "#ffffff", "bold", family=SERIF))
        out.append(text(x + T_PAD + 36, y + 31, name.upper(), 17, col, "bold", "start", SERIF,
                        'letter-spacing="1.5"'))
    # blocks
    for i, (key, title, lines, _) in enumerate(STAGES):
        x, y = pos[i]
        col = colour_of(i)
        out.append(box3d(x, y, W_BOX, H_BOX, DX, DY, col, shade(col, 0.28), shade(col, -0.30),
                         shade(col, -0.45), 0.8, 'filter="url(#sh)"'))
        px, py = x + INSET, y + INSET
        out.append(f'<rect x="{px}" y="{py}" width="{PANEL_W}" height="{PANEL_H}" rx="3" '
                   f'fill="#ffffff" stroke="{shade(col, -0.35)}" stroke-width="0.8"/>')
        sc = PANEL_W / IW
        out.append(f'<svg x="{px}" y="{py + (PANEL_H - IH * sc) / 2:.1f}" width="{PANEL_W}" '
                   f'height="{IH * sc:.1f}" viewBox="0 0 {IW} {IH}">{STAGES[i][3](T, f"s{i}")}</svg>')
        cy = py + PANEL_H + 30
        out.append(text(x + INSET, cy, f"{i + 1}", 17, shade(col, 0.70), "bold", "start", SERIF))
        out.append(text(x + INSET + 20, cy, title, 17, "#ffffff", "bold", "start", SERIF))
        for k, ln in enumerate(lines):
            out.append(text(x + INSET + 20, cy + 21 + k * 17, ln, 12.5, shade(col, 0.80), "normal",
                            "start"))
    # arrows inside a tray
    for _, _, members, _ in GROUPS:
        for a, b in zip(members, members[1:]):
            (xa, ya), (xb, _) = pos[a], pos[b]
            yy = ya + PANEL_H / 2 + INSET
            out.append(f'<line x1="{xa + W_BOX + DX + 4}" y1="{yy}" x2="{xb - 6}" y2="{yy}" '
                       f'stroke="#3f3f46" stroke-width="2.4" marker-end="url(#ar)"/>')
    # wide block arrows between trays
    for (x, y, w, h), (x2, _, _, _) in zip(trays, trays[1:]):
        x0, x1, cy = x + w + T_DX + 8, x2 - 8, y + h / 2 + T_DY / 2
        out.append(f'<polygon points="{x0},{cy - 11} {x1 - 18},{cy - 11} {x1 - 18},{cy - 22} '
                   f'{x1},{cy} {x1 - 18},{cy + 22} {x1 - 18},{cy + 11} {x0},{cy + 11}" '
                   f'fill="#52525b"/>')
    out.append('</svg>')
    return "\n".join(out)


# ---------------------------------------------------------------- draw.io

def build_drawio(T) -> str:
    pos, trays, W, H = layout()
    cells, n = [], [2]

    def nid():
        n[0] += 1
        return f"c{n[0]}"

    def cell(style, x, y, w, h, value=""):
        i = nid()
        cells.append(f'<mxCell id="{i}" value="{esc(value)}" style="{esc(style)}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" as="geometry"/>'
                     f'</mxCell>')
        return i

    # draw.io cube depth is equal on both axes; flipH puts it on the top/right
    tray_ids = []
    for (letter, name, members, col), (x, y, w, h) in zip(GROUPS, trays):
        tray_ids.append(cell(f"shape=cube;html=1;size={T_DX};flipH=1;fillColor={shade(col, 0.93)};"
                             f"strokeColor={shade(col, 0.55)};darkOpacity=0.06;darkOpacity2=0.03;",
                             x, y - T_DX, w + T_DX, h + T_DX + T_THICK))
        cell(f"text;html=1;align=left;verticalAlign=middle;fontFamily=Times New Roman;"
             f"fontSize=17;fontStyle=1;fontColor={col};",
             x + T_PAD, y + 12, w - 2 * T_PAD, 26,
             f'<span style="background:{col};color:#fff;padding:0 6px">&nbsp;{letter}&nbsp;</span>'
             f'&nbsp; {esc(name.upper())}')
    cubes = []
    for i, (key, title, lines, _) in enumerate(STAGES):
        x, y = pos[i]
        col = colour_of(i)
        cubes.append(cell(f"shape=cube;html=1;size={DX};flipH=1;fillColor={col};"
                          f"strokeColor={shade(col, -0.45)};darkOpacity=0.3;darkOpacity2=0.12;shadow=1;",
                          x, y - DX, W_BOX + DX, H_BOX + DX))
        px, py = x + INSET, y + INSET
        cell(f"rounded=1;arcSize=2;fillColor=#ffffff;strokeColor={shade(col, -0.35)};",
             px, py, PANEL_W, PANEL_H)
        b64 = base64.b64encode(illustration_svg(i, T).encode()).decode()
        sc = PANEL_W / IW
        cell(f"shape=image;imageAspect=1;aspect=fixed;image=data:image/svg+xml,{b64};",
             px, py + (PANEL_H - IH * sc) / 2, PANEL_W, IH * sc)
        label = (f'<span style="font-family:Times New Roman;font-size:17px">'
                 f'<b><span style="color:{shade(col, 0.70)}">{i + 1}</span>&nbsp; {esc(title)}</b></span><br>'
                 + "<br>".join(f'<span style="font-size:12.5px;color:{shade(col, 0.80)}">{esc(l)}</span>'
                               for l in lines))
        cell("text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontColor=#ffffff;"
             "fontFamily=Roboto;", x + INSET - 2, py + PANEL_H + 10, PANEL_W, 76, label)
    thin = "html=1;endArrow=block;endFill=1;strokeWidth=2.4;strokeColor=#3f3f46;endSize=6;"
    for _, _, members, _ in GROUPS:
        for a, b in zip(members, members[1:]):
            cells.append(f'<mxCell id="{nid()}" style="{esc(thin)}exitX=1;exitY=0.35;entryX=0;entryY=0.35;" '
                         f'edge="1" parent="1" source="{cubes[a]}" target="{cubes[b]}">'
                         f'<mxGeometry relative="1" as="geometry"/></mxCell>')
    for (x, y, w, h), (x2, _, _, _) in zip(trays, trays[1:]):
        cell("shape=singleArrow;html=1;arrowWidth=0.5;arrowSize=0.4;fillColor=#52525b;strokeColor=none;",
             x + w + T_DX + 8, y + h / 2 + T_DY / 2 - 22, x2 - x - w - T_DX - 16, 44)
    return ('<mxfile host="app.diagrams.net"><diagram name="Fig 2 - C2">'
            f'<mxGraphModel dx="{W:.0f}" dy="{H:.0f}" grid="0" guides="1" page="1" pageWidth="{W:.0f}" '
            f'pageHeight="{H:.0f}" background="#ffffff"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            + "".join(cells) + '</root></mxGraphModel></diagram></mxfile>')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="output path without extension")
    a = ap.parse_args()
    T = load_images()
    with open(a.out + ".svg", "w") as f:
        f.write(build_svg(T))
    with open(a.out + ".drawio", "w") as f:
        f.write(build_drawio(T))
    for ext in (".svg", ".drawio"):
        print(a.out + ext, os.path.getsize(a.out + ext) // 1024, "KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
