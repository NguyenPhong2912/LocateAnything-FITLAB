# LocateAnything on FITLAB

Research code to improve both the decoding and the weights of
[LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B) (NVIDIA, arXiv:2605.27365).
Everything runs on shared Quadro RTX 6000 24GB GPUs (Turing, sm_75).

**Research question:** why does parallel box decoding (`fast`, MTP) lose most to autoregressive
decoding (`slow`) on aligned layouts (OCR, documents, tables, shelves), and how can we close the gap?

> Model weights, datasets and run outputs are **not** in this repository: the NVIDIA license is
> non-commercial research only, with no redistribution of the weights. See [Setup](#setup).

## Course submission

The report and figures are in [`Đồ án/`](Đồ%20án/):

- `BaoCao_LocateAnything_TaiHien_6trang` (.docx/.pdf): 6-page reproduction report
- `BaoCao_LocateAnything_6trang`, `BaoCao_LocateAnything_ChiTiet` (.docx/.pdf): 6-page IEEE and detailed reports
- `hinh/`: figures and the scripts that build them
- `demo/demo.html`: offline demo page (open in a browser); live demo server: `scripts/demo_server.py`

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
env/               pinned requirements, fitlab.env (paths), machine notes
Đồ án/             course report, figures, demo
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
