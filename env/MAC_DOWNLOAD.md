# Commands to run on the Mac (large files; FITLAB network is too slow)

Set `ROOT` to this project folder inside iDragonCloud on the Mac:

```bash
ROOT=~/iDragonCloud/NVIDIALOCATEANYTHING   # adjust to the real Mac path
```

## 1. Model weights (~7-14 GB)

```bash
pip install -U "huggingface_hub[cli]"
hf download nvidia/LocateAnything-3B --local-dir "$ROOT/models/LocateAnything-3B"
```

## 2. torch + torchvision wheels for FITLAB (Linux x86_64, glibc 2.43, Python 3.11, CUDA 12.8)

```bash
mkdir -p "$ROOT/wheels"
pip download torch==2.10.0 torchvision==0.25.0 \
  --index-url https://download.pytorch.org/whl/cu128 \
  --extra-index-url https://pypi.org/simple \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
  --platform manylinux_2_27_x86_64 --platform manylinux_2_17_x86_64 \
  --python-version 3.11 --implementation cp --abi cp311 \
  --only-binary=:all: -d "$ROOT/wheels"
```

This pulls torch plus its nvidia-* / triton dependencies (~3-4 GB total).

## After sync finishes (on FITLAB)

```bash
bash env/setup_venv.sh torch
bash env/setup_venv.sh post
bash scripts/env_check.sh
```

## 3. Full offline wheel set for coder-2474802010304 (no internet; system Python 3.12, glibc 2.39)

This machine cannot reach PyPI at all, so the small packages come from the Mac too (~3.5-4.5 GB in total, mostly torch + nvidia-*).

```bash
mkdir -p "$ROOT/wheels/py312"
pip download -r "$ROOT/env/requirements-offline-py312.txt" \
  --index-url https://download.pytorch.org/whl/cu128 \
  --extra-index-url https://pypi.org/simple \
  --platform manylinux_2_28_x86_64 --platform manylinux_2_27_x86_64 \
  --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 \
  --platform manylinux2010_x86_64 --platform manylinux1_x86_64 --platform any \
  --python-version 3.12 --implementation cp --abi cp312 --abi abi3 --abi none \
  --only-binary=:all: -d "$ROOT/wheels/py312"
```

After sync finishes (on coder-2474802010304):

```bash
bash env/setup_venv.sh offline312
source env/fitlab.env && python -c "import torch; print(torch.cuda.get_device_capability())"   # (7, 5)
```
