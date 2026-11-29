# Extract demo data (images + greedy predictions of fast/hybrid/slow + aggregate metrics) from the P1 bal run.
# Run from repo root: source env/fitlab.env; PYTHONPATH=src ~/.venv/bin/python "Đồ án/demo/build_demo_data.py" OUT.json [OUT.html]
import base64, io, json, sys, collections, statistics as st
from PIL import Image
from la.data.registry import load_dataset

R = 'runs/coder-2474802010304/'
BAL = R + '20261029-1923_p1_bal/'
DS = ['SROIE', 'HierText', 'DocLayNet', 'Dense200', 'COCO']
MODES = ['fast', 'hybrid', 'slow']
PAPER = {'SROIE': (38.8, 39.3, 64.4), 'HierText': (28.8, 29.1, 43.2), 'DocLayNet': (67.2, 77.7, 80.4),
         'Dense200': (46.8, 61.3, 61.5), 'COCO': (52.2, 54.7, 55.1)}
MAXSIDE = 1000


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def match(pred, gt, thr=0.5):
    used, ok = set(), []
    for p in pred:
        best, bj = thr, -1
        for j, g in enumerate(gt):
            if j not in used:
                v = iou(p, g)
                if v >= best:
                    best, bj = v, j
        ok.append(bj >= 0)
        if bj >= 0:
            used.add(bj)
    tp = sum(ok)
    return ok, (2 * tp / (len(pred) + len(gt)) if (pred or gt) else 1.0)


# aggregate metrics: 3 sampled seeds -> mean, std; greedy separately
G = collections.defaultdict(list)
for g in json.load(open(BAL + 'metrics.json'))['groups']:
    G[(g['dataset'], g['mode'], g['greedy'])].append(g['compat'])
agg = {}
for d in DS:
    agg[d] = {}
    for i, m in enumerate(MODES):
        xs = [100 * c['f1_miou'] for c in G[(d, m, False)]]
        gr = G[(d, m, True)]
        agg[d][m] = {'mean': round(st.mean(xs), 1), 'std': round(st.stdev(xs), 1) if len(xs) > 1 else 0.0,
                     'greedy': round(100 * gr[0]['f1_miou'], 1) if gr else None, 'paper': PAPER[d][i],
                     'by_thr': {t: round(100 * st.mean(c['by_thr'][t]['F1'] for c in G[(d, m, False)]), 1)
                                for t in G[(d, m, False)][0]['by_thr']}}

# greedy predictions per image
P = collections.defaultdict(dict)
for line in open(BAL + 'preds.jsonl'):
    r = json.loads(line)
    if r['greedy']:
        P[(r['dataset'], r['mode'])][r['sample_id']] = r

samples = []
for d in DS:
    S = {s.sample_id: s for s in load_dataset(d, 'bal')}
    cands = []
    for sid, s in S.items():
        gt = [g.xyxy for g in s.gt if g.kind == 'box' and not g.ignore]
        if not (6 <= len(gt) <= 70) or any(sid not in P[(d, m)] for m in MODES):
            continue
        boxes = {m: [it['xyxy'] for it in P[(d, m)][sid]['items'] if it['kind'] == 'box' and it['xyxy']] for m in MODES}
        if len(boxes['fast']) > 1.5 * len(gt):
            continue
        f1 = {m: match(boxes[m], gt)[1] for m in MODES}
        cands.append((f1['slow'] - f1['fast'], sid, s, gt, boxes))
    cands.sort(key=lambda c: c[0])
    picks = [cands[-1], cands[len(cands) // 2]]  # largest fast->slow gap, and a typical image
    for gap, sid, s, gt, boxes in picks:
        im = Image.open(s.image_path).convert('RGB')
        W, H = im.size
        k = min(1.0, MAXSIDE / max(W, H))
        im = im.resize((round(W * k), round(H * k)), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=72, optimize=True)
        nb = lambda b: [round(b[0] / W, 4), round(b[1] / H, 4), round(b[2] / W, 4), round(b[3] / H, 4)]
        modes = {}
        for m in MODES:
            r = P[(d, m)][sid]
            ok, f1 = match(boxes[m], gt)
            ds_ = r.get('decode_stats') or {}
            modes[m] = {
                'boxes': [nb(b) for b in boxes[m]], 'ok': ok,
                'labels': [it['label'] for it in r['items'] if it['kind'] == 'box' and it['xyxy']],
                'f1': round(100 * f1, 1),
                'n_forward': ds_.get('n_forward'), 'n_mtp': ds_.get('n_mtp_forward'), 'n_ar': ds_.get('n_ar_forward'),
                'switch_to_ar': ds_.get('switch_to_ar'),
                'n_tokens': r['timing']['n_new_tokens'], 't_gen': round(r['timing']['t_generate_s'], 2),
                'raw': r['raw_answer'][:700] + ('…' if len(r['raw_answer']) > 700 else ''),
            }
        samples.append({'dataset': d, 'id': sid, 'prompt': P[(d, 'slow')][sid]['prompt'], 'wh': [W, H],
                        'img': 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode(),
                        'gt': [nb(b) for b in gt], 'modes': modes,
                        'kind': 'gap' if (gap, sid) == (picks[0][0], picks[0][1]) else 'typical'})
        print(d, sid, len(gt), {m: modes[m]['f1'] for m in MODES}, len(buf.getvalue()) // 1024, 'KB')

json.dump({'agg': agg, 'samples': samples}, open(sys.argv[1], 'w'), ensure_ascii=False)

# Optional: render the self-contained demo page next to the JSON (demo_template.html + data).
if len(sys.argv) > 2:
    import os
    tpl = open(os.path.join(os.path.dirname(__file__), 'demo_template.html'), encoding='utf-8').read()
    open(sys.argv[2], 'w', encoding='utf-8').write(
        tpl.replace('__DATA__', json.dumps({'agg': agg, 'samples': samples}, ensure_ascii=False)))
    print('wrote', sys.argv[2])
