# LocateAnything on FITLAB

Research code to improve both the decoding and the weights of
[LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B) (NVIDIA, arXiv:2605.27365).
Everything runs on shared Quadro RTX 6000 24GB GPUs (Turing, sm_75).

**Research question:** why does parallel box decoding (`fast`, MTP) lose most to autoregressive
decoding (`slow`) on aligned layouts (OCR, documents, tables, shelves), and how can we close the gap?

> Model weights, datasets and run outputs are **not** in this repository: the NVIDIA license is
> non-commercial research only, with no redistribution of the weights. See [Setup](#setup).

## Status (2026-11-05)

| Item | State | Main result | Details |
|---|---|---|---|
| P1: reproduce the paper's Table 12 trend | done | fast/hybrid trail slow by 17–28 F1 on OCR, as in the paper | [results/p1_dev.md](results/p1_dev.md), [results/coco_check.md](results/coco_check.md) |
| C5: error analysis | done | the OCR fast–slow gap is mostly missed GT + background boxes; Frankenboxes are only 2–3% | [results/c5_dev.md](results/c5_dev.md) |
| Diagnosis: NTP vs MTP (teacher-forced) | done | MTP coordinates are predicted independently inside a block; NTP 68.9 vs MTP 64.1 mIoU; MTP errors are jumps to another object's coordinate | [results/c3_ntp_vs_mtp.md](results/c3_ntp_vs_mtp.md) |
| C2 v2: label-free AR→parallel self-distillation (LoRA) | seed 0 ✓, seed 1 failed the COCO guard, seed 2 running | seed 0 fast: HierText +2.6, DocLayNet +4.5, Dense200 +5.7; no RefCOCOg regression | [notes/design/c2_v2.md](notes/design/c2_v2.md), [results/refcocog_v2.md](results/refcocog_v2.md) |
| C3 v1/v2: dependent coordinate head on frozen features | negative | +0.3–0.6 mIoU only; fixes far blocks, damages near ones | [results/c3_v1_diagnosis.md](results/c3_v1_diagnosis.md), [results/c3_v2_head.md](results/c3_v2_head.md) |
| C3b: box-aligned draft-conditioned refinement (gated LoRA) | code + CPU tests done, GPU queued | — | [notes/design/c3b_refine.md](notes/design/c3b_refine.md) |

The running log of every experiment is [notes/experiments.md](notes/experiments.md).

## Repository layout

```
src/la/            library (import as `la`)
  turing.py, model.py    load in fp16 + SDPA with Turing patches, adapter merge, VRAM grab
  decoding/              stock-equivalent decode loop, penalties (P2), verify (P3), C3b refine
  metrics/               LA/Rex-compatible F1@IoU, COCO FastEvaluate port, pointing
  data/                  dataset registry, Rex-Omni eval loader, official train loaders, splits
  runner/                eval runner (resume, OOM/NO_VRAM handling), run dirs, GPU helpers
  train/                 LoRA, dual NTP+MTP SDPA mask, C2 distillation, C3b refine, GRPO (C1)
  heads/                 C3 v1/v2 coordinate heads (negative result, kept for the paper)
scripts/           entry points: eval.py, train.py, score.py, aggregate.py, c2_select.py,
                   c3_*.py, c3b_*.py, launchers (run_eval.sh, run_train.sh, run_c2_chain.sh),
                   chain_hooks/ (late-bound steps of the training chain), downloads
configs/           one YAML per experiment; configs/subsets and configs/splits hold the
                   fixed eval subsets and the train/eval split files
tests/             pytest suite (CPU only)
results/           small committed result tables (Markdown/CSV/JSON)
notes/             experiment log, design docs (notes/design/), novelty check
env/               pinned requirements, fitlab.env (paths), machine notes
CLAUDE.md          working rules for this project (Vietnamese)
```

## Setup

1. Python 3.12 venv with torch 2.10 + cu128, transformers 4.57.1, peft
   (lock files: `env/requirements-lock-*.txt`).
2. Download the weights from Hugging Face (`nvidia/LocateAnything-3B`) and the eval data
   (`bash scripts/download_data.sh`; train data: `bash scripts/download_train_data.sh`).
3. `source env/fitlab.env` sets `SHARED`, `LA_MODEL_DIR`, `DATA_DIR`, `HF_HOME`.

Turing rules: never bfloat16, flash-attn, `la_flash` or MagiAttention. Load with
`torch.float16` and PyTorch SDPA.

## Common commands

```bash
source env/fitlab.env
.venv312/bin/python -m pytest -q                      # CPU test suite
python scripts/smoke_test.py --config configs/smoke.yaml
bash scripts/run_eval.sh configs/p1_bal.yaml          # eval (waits for VRAM, resumable)
python scripts/train.py --config configs/c2_v2.yaml --estimate
bash scripts/run_c2_chain.sh                          # C2/C3 chain (train, select, eval, hooks)
python scripts/score.py --run-dir RUN_DIR             # rescore a run
```

## Evaluation protocol

- Primary: compare with the stock checkpoint on the same machine, subsets and seeds; only the
  weights or the decoding change.
- Sampling as in the paper: `temperature=0.7, top_p=0.9, repetition_penalty=1.1`. Seeds 0–2
  (mean ± std) plus one greedy run.
- Metrics: F1 at IoU 0.5, 0.95 and the 0.5:0.05:0.95 mean; hybrid fallback rate; decode time
  relative to `slow` on the same machine.
- No regression is allowed on COCO and RefCOCOg. Train and eval images are de-duplicated.

## License

Code in this repository: research use. The LocateAnything-3B weights and model code are under
NVIDIA's license (non-commercial research only) and are not redistributed here.
