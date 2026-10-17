"""C2: self-distillation from the model's own AR (slow) mode into its parallel (MTP) stream.

Two pieces, both opt-in through `train.distill` (default: off, P4 behaviour unchanged):

1. Sequence-level KD (main variant). `scripts/c2_pseudolabel.py` decodes training images
   with the stock decoder in `slow` mode (labels are never read) and stores the answer ids
   in a jsonl (`la.c2_pseudo/1`). Training then builds the usual NTP + MTP layout
   (`la.train.targets.build_sequence`) on the pseudo-label answer instead of the GT answer,
   so `L_ntp + w * L_mtp` is cross-entropy on AR samples, i.e. sequence-level distillation
   of the AR stream into the MTP stream (Kim & Rush, 2016). A fraction of samples can keep
   GT targets (`mix_gt_frac`) and some datasets (COCO replay) always use GT.
   The pseudo answer keeps the model's own emission order; `train.box_order` only applies
   to GT targets.

2. Token-level conditional KL (ablation, `kl_weight > 0`): in the same forward, every MTP
   row that predicts answer token t is paired with the x0 (NTP) row that predicts the same
   token, and KL(stopgrad(p_NTP) || p_MTP) is added. See `kl_ntp_to_mtp` for why this
   variant may encourage "Frankenboxes".

torch is imported lazily: the config, the pseudo-label store and the pairing logic load and
are tested without it.
"""
from __future__ import annotations

import json
import math
import os
import random
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable, Literal, Mapping, Optional, Sequence

from la import tokens as T
from la.train.targets import IGNORE, split_units

PSEUDO_SCHEMA = "la.c2_pseudo/1"
UNIT_KINDS = ("ref", "box", "point", "none", "end")


# --- config -----------------------------------------------------------------------------------

@dataclass
class DistillCfg:
    """`train.distill` of a training config. The defaults reproduce plain P4 training."""
    source: Literal["gt", "pseudo", "mix"] = "gt"
    pseudo_path: Optional[str] = None           # jsonl written by scripts/c2_pseudolabel.py
    mix_gt_frac: float = 0.0                    # source=mix: P(GT target) per sample and epoch
    gt_datasets: tuple[str, ...] = ("COCO",)    # always GT targets (replay against forgetting)
    pick: Literal["random", "greedy", "first"] = "random"   # which pseudo answer when several
    missing: Literal["drop", "gt"] = "drop"     # sample without a valid pseudo label
    kl_weight: float = 0.0                      # > 0 adds the token-level KL ablation term
    kl_tau: float = 1.0
    kl_kinds: tuple[str, ...] = ("box", "ref")  # block kinds whose rows get the KL term
    kl_chunk: int = 256


def distill_enabled(d: DistillCfg) -> bool:
    return d.source != "gt" or d.kl_weight > 0


def validate_distill(d: DistillCfg) -> None:
    if d.source in ("pseudo", "mix") and not d.pseudo_path:
        raise ValueError(f"train.distill.source={d.source} needs train.distill.pseudo_path")
    if not 0.0 <= d.mix_gt_frac <= 1.0:
        raise ValueError("train.distill.mix_gt_frac must be in [0, 1]")
    if d.source != "mix" and d.mix_gt_frac != 0.0:
        raise ValueError("train.distill.mix_gt_frac is only used with source: mix")
    if d.kl_weight < 0 or not d.kl_tau > 0 or d.kl_chunk < 1:
        raise ValueError("train.distill: kl_weight >= 0, kl_tau > 0, kl_chunk >= 1")
    bad = [k for k in d.kl_kinds if k not in UNIT_KINDS]
    if bad:
        raise ValueError(f"train.distill.kl_kinds: unknown kinds {bad} (allowed {UNIT_KINDS})")
    if d.kl_weight > 0 and not d.kl_kinds:
        raise ValueError("train.distill.kl_kinds must not be empty when kl_weight > 0")


# --- pseudo-label records -------------------------------------------------------------------------

def clean_answer_ids(ids: Sequence[int]) -> tuple[Optional[list[int]], Optional[str]]:
    """Generated ids -> training answer ids, or (None, reason).

    Cuts after the first <|im_end|> (inclusive). Invalid: no <|im_end|> (hit max_new_tokens),
    an empty answer, block-only tokens (<null>, <text_mask>) or a malformed <box>.
    """
    ids = [int(t) for t in ids]
    if T.IM_END not in ids:
        return None, "no_im_end"
    ids = ids[:ids.index(T.IM_END) + 1]
    if len(ids) < 2:
        return None, "empty"
    if any(t in (T.NULL, T.TEXT_MASK, T.IMG_CONTEXT) for t in ids):
        return None, "block_token"
    try:
        split_units(ids)
    except ValueError:
        return None, "malformed"
    return ids, None


def make_record(dataset: str, sample_id: str, tag: str, new_token_ids: Sequence[int], text: str,
                **meta: Any) -> dict:
    """One jsonl row. `tag` is "greedy" or "s<seed>"; `meta` holds decode settings and timing."""
    ids, reason = clean_answer_ids(new_token_ids)
    return {"schema": PSEUDO_SCHEMA, "dataset": dataset, "sample_id": sample_id, "tag": tag,
            "valid": ids is not None, "invalid_reason": reason,
            "answer_ids": ids if ids is not None else [int(t) for t in new_token_ids],
            "answer_text": text, "n_tokens": len(new_token_ids), **meta}


def append_record(path: str, rec: Mapping[str, Any]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_records(path: str) -> list[dict]:
    """All rows; a torn (unparsable) line, e.g. from a crash mid-write, is skipped."""
    out: list[dict] = []
    if not os.path.exists(path):
        return out
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("schema") == PSEUDO_SCHEMA:
                out.append(row)
    return out


def repair_jsonl(path: str) -> int:
    """Drop a torn last line in place before appending (resume). Returns lines dropped."""
    if not os.path.exists(path):
        return 0
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    keep, dropped = [], 0
    for line in lines:
        try:
            json.loads(line)
            keep.append(line if line.endswith("\n") else line + "\n")
        except json.JSONDecodeError:
            dropped += 1 if line.strip() else 0
    if dropped or (lines and not lines[-1].endswith("\n")):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.writelines(keep)
        os.replace(tmp, path)
    return dropped


def done_keys(path: str) -> set[tuple[str, str, str]]:
    """(dataset, sample_id, tag) already in the file (valid or not: a retry would repeat it)."""
    return {(r["dataset"], r["sample_id"], r["tag"]) for r in read_records(path)}


class PseudoStore:
    """Valid pseudo answers by (dataset, sample_id)."""

    def __init__(self, records: Iterable[Mapping[str, Any]]) -> None:
        self.by_key: dict[tuple[str, str], list[dict]] = {}
        self.stats: Counter = Counter()
        for r in records:
            self.stats["rows"] += 1
            if not r.get("valid"):
                self.stats[f"invalid_{r.get('invalid_reason')}"] += 1
                continue
            ids, reason = clean_answer_ids(r["answer_ids"])     # re-check: file may be edited
            if ids is None:
                self.stats[f"invalid_{reason}"] += 1
                continue
            self.stats["valid"] += 1
            self.by_key.setdefault((r["dataset"], r["sample_id"]), []).append({**r, "answer_ids": ids})
        for v in self.by_key.values():
            v.sort(key=lambda r: (r["tag"] != "greedy", r["tag"]))     # greedy first, then s0, s1..

    @classmethod
    def load(cls, path: str) -> "PseudoStore":
        if not os.path.exists(path):
            raise FileNotFoundError(f"pseudo-label file {path} not found; run scripts/c2_pseudolabel.py")
        return cls(read_records(path))

    def __contains__(self, key: tuple[str, str]) -> bool:
        return key in self.by_key

    def __len__(self) -> int:
        return len(self.by_key)

    def choose(self, key: tuple[str, str], pick: str, rng: random.Random) -> Optional[dict]:
        recs = self.by_key.get(key)
        if not recs:
            return None
        if pick == "first":
            return recs[0]
        if pick == "greedy":
            g = [r for r in recs if r["tag"] == "greedy"]
            return g[0] if g else None
        return recs[rng.randrange(len(recs))]


def choose_target(d: DistillCfg, dataset: str, has_pseudo: bool, rng: random.Random) -> Optional[str]:
    """"gt", "pseudo" or None (drop) for one sample in one epoch. Draws from `rng` only for mix."""
    if d.source == "gt" or dataset in d.gt_datasets:
        return "gt"
    want = "pseudo"
    if d.source == "mix" and rng.random() < d.mix_gt_frac:
        want = "gt"
    if want == "pseudo" and not has_pseudo:
        return "gt" if d.missing == "gt" else None
    return want


class DistillItemBuilder:
    """Wraps an ItemBuilder: GT targets go through it, pseudo targets reuse its settings."""

    def __init__(self, base: Any, d: DistillCfg, store: PseudoStore) -> None:
        self.base, self.d, self.store = base, d, store
        self.counts: Counter = Counter()

    def __getattr__(self, name: str) -> Any:            # max_seq_len, end_style, ...
        if name in ("base", "d", "store", "counts"):
            raise AttributeError(name)
        return getattr(self.base, name)

    def build(self, sample: Any, policy: str, rng: random.Random) -> Any:
        key = (sample.dataset, sample.sample_id)
        sub = random.Random(rng.getrandbits(64))         # decision RNG, independent of the rest
        which = choose_target(self.d, sample.dataset, key in self.store, sub)
        self.counts[which or "dropped_no_pseudo"] += 1
        if which is None:
            return None
        if which == "gt":
            return self.base.build(sample, policy, rng)
        rec = self.store.choose(key, self.d.pick, sub)
        if rec is None:
            self.counts["dropped_no_pseudo"] += 1
            return None
        return self.build_from_answer(sample, rec["answer_ids"], rec.get("answer_text", ""), rng)

    def build_from_answer(self, sample: Any, answer_ids: Sequence[int], text: str,
                          rng: random.Random) -> Any:
        """Same as ItemBuilder.build, with given answer ids instead of the GT answer."""
        from la.data.images import load_image
        from la.model import prepare
        from la.prompts import build_prompt
        from la.train.dataset import BuiltItem
        from la.train.targets import build_sequence
        b = self.base
        ans = list(answer_ids)
        units = split_units(ans)
        image = load_image(sample)
        prompt = build_prompt(sample.task, sample.categories, style=b.prompt_style)
        prep = prepare(b.handle, image, prompt, short_side=b.short_side.get(sample.dataset))
        seq = build_sequence(prep.input_ids[0].tolist(), ans, units, b.max_blocks, rng,
                             end_style=b.end_style)
        if len(seq.input_ids) > b.max_seq_len:
            return None
        return BuiltItem(sample=sample, seq=seq, answer_text=text, prepared=prep)


def wrap_builder(d: DistillCfg, base: Any, log: Any = None) -> Any:
    """The training-set builder: `base` itself unless the distill source uses pseudo labels."""
    if d.source == "gt":
        return base
    store = PseudoStore.load(os.path.expandvars(d.pseudo_path or ""))
    if log is not None:
        log(f"distill: {len(store)} samples with pseudo labels from {d.pseudo_path} "
            f"({dict(store.stats)}), source {d.source}, mix_gt_frac {d.mix_gt_frac}, "
            f"gt_datasets {list(d.gt_datasets)}")
    if len(store) == 0:
        raise ValueError(f"no valid pseudo labels in {d.pseudo_path}")
    return DistillItemBuilder(base, d, store)


# --- token-level KL (ablation) ----------------------------------------------------------------

def ntp_mtp_pairs(position_ids: Sequence[int], targets: Sequence[int], x0_len: int,
                  block_starts: Sequence[int], block_kinds: Sequence[str],
                  kinds: Iterable[str], block_size: int = T.BLOCK_SIZE) -> tuple[list[int], list[int]]:
    """(x0_rows, mtp_rows): rows of the two streams that predict the same answer token.

    Block b starts at sequence index s with anchor position a = position_ids[s]; its row
    s + j predicts x0[a + 1 + j], and so does the x0 row a + j (NTP targets are x0[i + 1]).
    <null> padding rows (past the unit end, or an all-<null> end block) have no NTP partner
    and are skipped. Only blocks whose kind is in `kinds` contribute.
    """
    kinds = set(kinds)
    x0_rows: list[int] = []
    mtp_rows: list[int] = []
    for s, kind in zip(block_starts, block_kinds):
        if kind not in kinds:
            continue
        a = int(position_ids[s])
        for j in range(block_size):
            r = s + j
            t = int(targets[r])
            if t in (T.NULL, IGNORE):
                continue
            x = a + j
            if not 0 <= x <= x0_len - 2 or int(targets[x]) != t:
                raise ValueError(f"block at {s} row {j}: x0 row {x} does not predict token {t}")
            x0_rows.append(x)
            mtp_rows.append(r)
    return x0_rows, mtp_rows


def _chunk_kl(h_s: Any, h_t: Any, weight: Any, tau: float) -> Any:
    import torch
    import torch.nn.functional as F
    with torch.no_grad():                                   # teacher: NTP stream, stop-grad
        lt = F.log_softmax(F.linear(h_t.to(weight.dtype), weight).float() / tau, dim=-1)
    ls = F.log_softmax(F.linear(h_s.to(weight.dtype), weight).float() / tau, dim=-1)
    return (lt.exp() * (lt - ls)).sum(-1) * (tau * tau)


def kl_ntp_to_mtp(hidden: Any, lm_head_weight: Any, x0_rows: Any, mtp_rows: Any,
                  chunk: int = 256, tau: float = 1.0, use_checkpoint: bool = True) -> Any:
    """Per-pair KL(stopgrad(p_NTP) || p_MTP), fp32, shape [N], computed `chunk` pairs at a time.

    hidden: [L, D] final hidden states of one sequence; lm_head_weight: [V, D] (frozen);
    x0_rows / mtp_rows: index tensors or lists of equal length (see `ntp_mtp_pairs`). The
    teacher side is detached and both logit sets are recomputed in backward (checkpoint),
    so at most one [chunk, V] fp32 block per stream is alive at a time. Gradients flow only
    into the MTP rows of `hidden`. Multiplied by tau**2 as in Hinton et al.

    Caveat, why this is only an ablation: the NTP row for token a+1+j is conditioned on the
    TRUE prefix x0[..a+j], while the MTP row j of the block sees only x0[..a] and must
    predict a+1+j without the in-block tokens before it. Matching per-slot conditionals
    p_NTP(x_k | x_<k) with an MTP head that is then sampled independently per slot teaches
    it the conditional of each coordinate given the right earlier coordinates; when the
    true marginal over objects is multi-modal (several plausible next boxes), each slot can
    pick a different mode and the decoded block mixes coordinates of different objects
    (a "Frankenbox"). Sequence-level KD on whole AR samples (the main C2 variant) does not
    have this problem as strongly because every target block is one coherent object.
    """
    import torch
    from torch.utils.checkpoint import checkpoint
    xr = torch.as_tensor(x0_rows, dtype=torch.long, device=hidden.device)
    mr = torch.as_tensor(mtp_rows, dtype=torch.long, device=hidden.device)
    if xr.shape != mr.shape:
        raise ValueError("x0_rows and mtp_rows must have the same length")
    if mr.numel() == 0:
        return hidden.new_zeros(0, dtype=torch.float32)
    w = lm_head_weight.detach()
    h_t_all = hidden.detach()[xr]
    h_s_all = hidden[mr]
    outs = []
    for s in range(0, mr.numel(), chunk):
        h_s, h_t = h_s_all[s:s + chunk], h_t_all[s:s + chunk]
        if use_checkpoint and torch.is_grad_enabled() and h_s.requires_grad:
            outs.append(checkpoint(_chunk_kl, h_s, h_t, w, tau, use_reentrant=False))
        else:
            outs.append(_chunk_kl(h_s, h_t, w, tau))
    return torch.cat(outs)


@dataclass
class _KlInfo:
    kl: float = math.nan
    n_kl: int = 0


def distill_step_forward(handle: Any, peft_lm: Any, batch: dict, ce_chunk: int = 512,
                         mtp_weight: float = 1.0, kl_weight: float = 0.0, kl_tau: float = 1.0,
                         kl_kinds: Sequence[str] = ("box", "ref"), kl_chunk: int = 256) -> Any:
    """`la.train.forward.train_step_forward` + `kl_weight * mean KL(p_NTP || p_MTP)`.

    Returns a LossOut with two extra attributes: `kl` (float, nan without pairs) and `n_kl`.
    The LM forward is the same as train_step_forward's (kept in sync by hand).
    """
    from la.train.forward import chunked_ce, reduce_losses, vision_embeds
    lm = peft_lm.base_model.model
    if not lm.model.training:
        raise RuntimeError("language model must be in train mode (training mask path)")
    ids = batch["input_ids"]
    vit = batch.get("vit_embeds")
    if vit is None:
        vit = vision_embeds(handle, batch["pixel_values"], batch["image_grid_hws"])
    emb = lm.model.embed_tokens(ids)
    sel = ids == T.IMG_CONTEXT
    if int(sel.sum()) != vit.shape[0]:
        raise ValueError(f"{int(sel.sum())} <IMG_CONTEXT> tokens but {vit.shape[0]} visual embeddings")
    emb = emb.masked_scatter(sel.unsqueeze(-1), vit.to(emb.dtype))
    out = lm.model(inputs_embeds=emb, position_ids=batch["position_ids"], use_cache=False,
                   return_dict=True)
    h = out.last_hidden_state[0]
    tgt = batch["targets"][0]
    rows = (tgt != IGNORE).nonzero().squeeze(1)
    row_loss = chunked_ce(h[rows], lm.lm_head.weight, tgt[rows], chunk=ce_chunk)
    res = reduce_losses(row_loss, rows, int(batch["x0_len"]), mtp_weight=mtp_weight,
                        block_starts=batch.get("block_starts"), block_kinds=batch.get("block_kinds"))
    info = _KlInfo()
    if kl_weight > 0:
        xr, mr = ntp_mtp_pairs(batch["position_ids"][0].tolist(), tgt.tolist(), int(batch["x0_len"]),
                               batch.get("block_starts") or [], batch.get("block_kinds") or [], kl_kinds)
        if mr:
            kl = kl_ntp_to_mtp(h, lm.lm_head.weight, xr, mr, chunk=kl_chunk, tau=kl_tau).mean()
            res.loss = res.loss + kl_weight * kl
            info = _KlInfo(float(kl.detach()), len(mr))
    res.kl, res.n_kl = info.kl, info.n_kl                   # type: ignore[attr-defined]
    return res


def counts_line(builder: Any) -> Optional[str]:
    c = getattr(builder, "counts", None)
    if not isinstance(c, Counter) or not c:
        return None
    return " ".join(f"{k}={v}" for k, v in sorted(c.items()))


__all__ = ["DistillCfg", "DistillItemBuilder", "PseudoStore", "PSEUDO_SCHEMA", "append_record",
           "choose_target", "clean_answer_ids", "distill_enabled", "distill_step_forward",
           "done_keys", "kl_ntp_to_mtp", "make_record", "ntp_mtp_pairs", "read_records",
           "repair_jsonl", "validate_distill", "wrap_builder", "counts_line"]
