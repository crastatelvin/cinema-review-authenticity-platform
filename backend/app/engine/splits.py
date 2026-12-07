"""Leakage-safe dataset splitting (P2-16).

Protocol (see docs/ml-training.md):
- Split BY TITLE, never by review: reviews of one film share cast
  names, style and release context — row-wise splits leak all three.
- Temporal split for temporal features: train on earlier offsets,
  test on later ones.
- The golden set is frozen by content hash; changing it requires a
  new version entry, never an in-place edit.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict


def split_by_title(
    rows: list[dict],
    seed: int = 42,
    train_ratio: float = 0.7,
    valid_ratio: float = 0.15,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Group-disjoint train/valid/test split keyed on title_key."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row.get("title_key") or "unknown"].append(row)
    titles = sorted(groups)
    rng = random.Random(seed)
    rng.shuffle(titles)
    n_train = int(len(titles) * train_ratio)
    n_valid = int(len(titles) * valid_ratio)
    train_titles = set(titles[:n_train])
    valid_titles = set(titles[n_train : n_train + n_valid])
    train = [r for r in rows if (r.get("title_key") or "unknown") in train_titles]
    valid = [r for r in rows if (r.get("title_key") or "unknown") in valid_titles]
    test = [r for r in rows if (r.get("title_key") or "unknown") not in train_titles | valid_titles]
    assert_no_leakage(train, valid, "train/valid")
    assert_no_leakage(train, test, "train/test")
    assert_no_leakage(valid, test, "valid/test")
    return train, valid, test


def temporal_split(rows: list[dict], cutoff_hours: float) -> tuple[list[dict], list[dict]]:
    """Train on reviews before the cutoff offset, test on/after it."""
    train = [r for r in rows if float(r.get("posted_offset_hours", 0)) < cutoff_hours]
    test = [r for r in rows if float(r.get("posted_offset_hours", 0)) >= cutoff_hours]
    return train, test


def assert_no_leakage(a: list[dict], b: list[dict], label: str = "") -> None:
    titles_a = {r.get("title_key") for r in a}
    titles_b = {r.get("title_key") for r in b}
    overlap = titles_a & titles_b
    if overlap:
        raise AssertionError(f"title leakage {label}: shared titles {sorted(str(t) for t in overlap)}")


def freeze_golden_set(rows: list[dict]) -> tuple[list[dict], str]:
    """Return (rows, sha256) for a frozen golden set snapshot."""
    canonical = json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()
    return list(rows), hashlib.sha256(canonical).hexdigest()
