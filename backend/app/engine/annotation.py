"""Annotation agreement math (P2-01): Cohen's kappa between annotators."""

from __future__ import annotations

from collections import Counter

LABELS = ("organic", "deceptive", "uncertain")


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa for two annotators over (a_label, b_label) pairs.

    Returns None when there are no pairs or a single label dominates
    both margins completely (kappa undefined).
    """
    if not pairs:
        return None
    n = len(pairs)
    agreements = sum(1 for a, b in pairs if a == b)
    po = agreements / n
    a_counts = Counter(a for a, _ in pairs)
    b_counts = Counter(b for _, b in pairs)
    pe = sum((a_counts.get(label, 0) / n) * (b_counts.get(label, 0) / n) for label in LABELS)
    if pe >= 1.0:
        return None
    return round((po - pe) / (1 - pe), 4)
