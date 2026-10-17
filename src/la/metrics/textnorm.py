"""Label normalization used by the LA/Rex eval code."""
from __future__ import annotations


def normalize_category_name(s: str) -> str:
    """Lowercase and keep alphabetic characters only.

    Port of `normalize_category_name` for task `common_object_detection` (LA-eval
    `other_metric.py:370-378`). `str.isalpha` is Unicode-aware, exactly as upstream, so
    "Café 12.50" -> "café" and purely numeric strings -> "".
    """
    return "".join(c.lower() for c in s if c.isalpha())


def lower_key(s: str) -> str:
    """Key transform of the pointing branch and the first pass of every branch (`k.lower()`)."""
    return s.lower()
