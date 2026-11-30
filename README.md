# LocateAnything on FITLAB

Research code for improving the parallel box decoding of
[LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B) (NVIDIA, arXiv:2605.27365),
built as a course project at Van Lang University. Everything runs on FITLAB's shared
Quadro RTX 6000 24 GB GPU (Turing, sm_75).

**Report (Vietnamese):** *Tự chưng cất và tinh chỉnh khối box cho giải mã song song trong mô hình
định vị ngôn ngữ thị giác LocateAnything-3B*
([PDF](docs/BaoCao_LocateAnything.pdf), [slides](docs/Slide_LocateAnything.pdf)).

**Team:** Nguyễn Thành Phong, Trần An Kỳ, Nguyễn Ngọc Hân, Nguyễn Hoàng Hải.

> Model weights, datasets and run outputs are **not** in this repository: the NVIDIA license is
> non-commercial research only, with no redistribution of the weights. See [Setup](#setup).

## Background

LocateAnything-3B emits each box as a 6-token block (`<box>`, x1, y1, x2, y2, `</box>`) and has
three decoding modes:

- `slow`: autoregressive, next-token prediction (NTP), one token per forward;
- `fast`: multi-token prediction (MTP), a whole box per forward (2–4× faster than `slow`);
- `hybrid`: MTP that falls back to NTP when a block is malformed or a coordinate is uncertain.

`fast` is close to `slow` on COCO but far behind on aligned layouts (receipts, scene text,
documents), and `hybrid` barely helps there.

## Research questions and results

| | Question | Answer |
| --- | --- | --- |
| RQ1 | Why does parallel decoding lose most on aligned layouts? | MTP predicts the wrong *set* of boxes (background boxes, duplicates, misses) and misreads text. "Franken-boxes" mixing two objects cost < 1 F1 point. (C5) |
| RQ2 | Can light training on one 24 GB GPU close the gap, with no new labels and no regression on COCO / RefCOCOg? | Yes, partly: self-distillation from the model's own `slow` answers (C2 v2). |
| RQ3 | Should the dependency between the 4 coordinates live in a small head or in the backbone? | A head on frozen features does not work (C3, negative result); C3b moves it into the backbone with a gated LoRA (trains stably, evidence still insufficient). |

Main result, C2 v2 vs. the stock checkpoint on the `bal` subsets (F1@mIoU × 100; `fast` = mean of
3 sampling seeds, `slow` = greedy; training seed 0):

| Dataset   | fast stock | fast C2 v2 | Δ fast | gap (slow − fast) stock | gap C2 v2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| SROIE     | 38.1 | 39.0 | +0.9 | 28.2 | 27.3 |
| HierText  | 29.5 | 32.1 | +2.6 | 17.1 | 15.4 |
| DocLayNet | 67.1 | 71.6 | +4.6 | 12.4 |  8.3 |
| Dense200  | 47.9 | 53.6 | +5.7 | 17.5 | 11.0 |
| COCO      | 77.7 | 76.7 | −1.0 | −0.3 |  1.4 |

COCO with greedy decoding is unchanged (77.5 vs. 77.3) and `fast` Acc@0.5 on 400 RefCOCOg
queries stays at 89.25. Limitation: only training seed 0 passed the anti-forgetting checkpoint
selector, so C2 v2 is a single-seed result. Full numbers and discussion are in the report.

## Experiment codes

Configs, scripts and comments use these phase codes:

| Code | What | Where | Status |
| --- | --- | --- | --- |
| P0 | Smoke test of the Turing port (fp16 + SDPA vs. fp32) | `scripts/smoke_test.py`, `configs/smoke*.yaml` | done |
| P1 | Stock baseline, 3 modes × (seeds 0–2 + greedy) | `configs/p1_*.yaml` | done (report baseline table) |
| P2 | Repetition-penalty variants (decoding only) | `la/decoding/penalty.py`, `configs/p2_*.yaml` | exploratory, not in report |
| P3 | Verify MTP drafts against exact AR rows (decoding only) | `la/decoding/verify.py`, `configs/p3_*.yaml` | exploratory, not in report |
| P4 | LoRA training on official train data, box-order variants | `la/train/`, `configs/p4_*.yaml` | training code reused by C2/C3b; not in report |
| C1 | Box-GRPO on the `fast` policy | `la/train/grpo.py`, `scripts/train_grpo.py`, `configs/c1_doc.yaml` | code only, not run |
| C2 | AR → parallel self-distillation (v1, v2) with a GT-label control arm | `la/train/distill.py`, `scripts/c2_*.py`, `configs/c2_*.yaml` | **main result** |
| C3 | Dependent coordinate head (v1, v2) | `la/heads/`, `scripts/c3_*.py` | negative result |
| C3b | Draft-conditioned box refinement with gated LoRA | `la/train/gated_lora.py`, `la/decoding/refine.py`, `scripts/c3b_*.py`, `configs/c3b_*.yaml` | trained, no paired `bal` eval yet |
| C5 | Error analysis by error type and by coordinate | `scripts/c5_analyze.py` | done (report) |
| C7 | Learned per-block decoding controller | `la/control/`, `scripts/c7_*.py`, `configs/c7_*.yaml` | exploratory, not in report |

## Repository layout

```text
src/la/                library (import as `la`)
  turing.py, model.py    load in fp16 + SDPA with the Turing patches, adapter merge, stock decoder
  offload.py             partial CPU offload of decoder layers when the shared GPU is short on VRAM
  config.py, schemas.py  eval config (YAML -> dataclasses) and shared record types
  parse.py, prompts.py, tokens.py, history.py, probes.py
                         answer parsing, task prompts, token ids, decode stats, fp16 probes
  decoding/              stock-equivalent decode loop, penalties (P2), verify (P3), C3b refine
  metrics/               LA/Rex-compatible F1@IoU, COCO FastEvaluate port, pointing, OCR text norm
  data/                  dataset registry, Rex-Omni eval loader, official train loaders, RefCOCOg, splits
  runner/                eval runner (resume, OOM/NO_VRAM handling), run dirs, seeding, GPU helpers
  train/                 LoRA, dual NTP+MTP SDPA mask, C2 distillation, C3b refine + gated LoRA, GRPO (C1)
  heads/                 C3 v1/v2 coordinate heads (negative result, kept for the report)
  control/               C7 learned decoding controller
scripts/
  smoke_test.py, eval.py, train.py, score.py, aggregate.py   main entry points
  c2_*.py, c3_*.py, c3b_*.py, c5_analyze.py, c7_*.py, train_grpo.py   per-experiment tools
  run_*.sh, queue.sh, side_worker.sh, c2_watchdog.sh, chain_hooks/    launchers for the shared GPU
  download_*.sh, check_data.py, build_subsets.py, build_refcocog_subset.py   data and weights
  colab_pack.py, colab/  pack a training run and train it on a Colab VM
  demo_server.py, demo_static/   live web demo (stock checkpoint, stdlib HTTP server)
configs/               one YAML per experiment
  subsets/               fixed eval subsets (mini / dev / bal, stratified, seed 0)
  splits/                train/eval split files, train-eval overlap and pixel-duplicate lists
env/                   requirements and lock files, setup_venv.sh, fitlab.env (paths), download notes
docs/                  LaTeX report and Beamer slides (sources + PDFs)
  figs/                  TikZ figures, charts (make_charts.py) and real qualitative examples
```

Code comments refer to internal design notes (`SPEC`, `data.md`, `turing.md`,
`decoding.md`, `training.md`, `notes/design/`) and to `results/`; these are not part of the
repository.

## Setup

1. **Python environment.** The experiments ran with Python 3.12, torch 2.10.0 + cu128,
   transformers 4.57.1, peft 0.21.2 (lock file: `env/requirements-lock-coder-2474802010304.txt`).
   `env/setup_venv.sh` builds a Python 3.11 venv in `.venv` in stages (`base`, `torch`, `post`),
   or a Python 3.12 venv fully offline from pre-downloaded wheels with `offline312`; see the
   `env/requirements-*.txt` files.
2. `source env/fitlab.env` sets `SHARED` (repo root), `LA_MODEL_DIR`, `DATA_DIR`, `HF_HOME`,
   offline Hugging Face mode, activates the venv and adds `src/` to `PYTHONPATH`.
3. **Weights:** `bash scripts/download_weights.sh "$LA_MODEL_DIR"` (or download
   `nvidia/LocateAnything-3B` from Hugging Face into `models/`). Pass the destination explicitly:
   the default path is FITLAB-specific.
4. **Data** (into `$DATA_DIR`): eval images `bash scripts/download_data.sh`, RefCOCOg
   `bash scripts/download_refcocog.sh`, official train splits `bash scripts/download_train_data.sh`;
   then `python scripts/check_data.py`. Details: `env/MAC_DOWNLOAD_DATA.md`.

Turing rules: never bfloat16, flash-attn, `la_flash` or MagiAttention. Load with
`torch.float16` and PyTorch SDPA (`la.turing` applies the patches).

## Common commands

```bash
source env/fitlab.env
python scripts/smoke_test.py --config configs/smoke.yaml           # P0: fp16 port vs. fp32
python scripts/eval.py --config configs/p1_bal.yaml --estimate     # time / VRAM estimate
bash scripts/run_eval.sh configs/p1_bal.yaml                       # eval in tmux (waits for VRAM, resumable)
python scripts/score.py --run-dir RUN_DIR                          # rescore a run offline
python scripts/aggregate.py --runs RUN_DIR [...] --out results/NAME.md   # results tables
python scripts/train.py --config configs/c2_v2.yaml --estimate     # training estimate
bash scripts/run_c2_chain.sh                                       # C2 chain: pseudo labels, train, select, eval
python scripts/c5_analyze.py --runs RUN_DIR [...]                  # C5 error analysis (CPU)
python scripts/demo_server.py --port 8780                          # live demo
```

Report figures: `python docs/figs/make_charts.py` writes the chart PDFs (numbers are embedded);
`PYTHONPATH=src python docs/figs/make_qual_small.py docs/figs/real/qual_small.png` redraws
Figure 1 and needs the P1 and C2 v2 run outputs in `runs/`.

## Evaluation protocol

- Data: Rex-Omni-EvalData (SROIE, HierText, DocLayNet, Dense200, COCO val2017), metric
  F1@mIoU; plus 400 RefCOCOg queries (Acc@0.5) as a forgetting check.
- Main subset `bal`: 50 images per dataset, stratified by box count with a fixed hash
  (`configs/subsets/*_bal50_s0.txt`). Train and eval images are de-duplicated by file name,
  content hash and pixel match.
- Sampling as in the paper: `temperature=0.7, top_p=0.9, repetition_penalty=1.1`, max 8192 tokens;
  seeds 0–2 (mean ± std) plus one greedy run.
- Every comparison is paired with the stock checkpoint: same machine, images and seeds; only the
  weights or the decoding change. No regression is allowed on COCO and RefCOCOg.
- Speed is decode time relative to `slow` in the same run; runs that share the GPU or use
  offload are not comparable for speed.

## License

Code in this repository: research use. The LocateAnything-3B weights and model code are under
NVIDIA's license (non-commercial research only) and are not redistributed here.
