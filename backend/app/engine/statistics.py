"""Statistical validity helpers (P1-37, plan §10.8).

Cluster bootstrap over authors already lives in aggregation; this
module adds the permutation test for cross-platform divergence (S8)
and Benjamini-Hochberg FDR control for multi-platform scans.
"""

from __future__ import annotations

import random


def permutation_test_high_risk_share(
    group_risks: list[float],
    rest_risks: list[float],
    threshold: float = 65.0,
    iterations: int = 2000,
    seed: int = 42,
) -> dict:
    """Two-sided permutation test on the high-risk share difference.

    Labels (risk >= threshold) are pooled and reshuffled; p is the
    share of permutations whose |difference| reaches the observed one.
    """
    if not group_risks or not rest_risks:
        return {"observed_diff": None, "p_value": None, "n_group": len(group_risks), "n_rest": len(rest_risks)}
    labels = [1 if r >= threshold else 0 for r in group_risks] + [1 if r >= threshold else 0 for r in rest_risks]
    n_group = len(group_risks)
    observed_diff = (sum(labels[:n_group]) / n_group) - (sum(labels[n_group:]) / len(rest_risks))
    rng = random.Random(seed)
    pooled = labels[:]
    exceedances = 0
    total_ones = sum(labels)
    for _ in range(iterations):
        rng.shuffle(pooled)
        group_perm = sum(pooled[:n_group]) / n_group
        rest_perm = (total_ones - sum(pooled[:n_group])) / len(rest_risks)
        if abs(group_perm - rest_perm) >= abs(observed_diff):
            exceedances += 1
    return {
        "observed_diff": round(observed_diff, 4),
        "p_value": round((exceedances + 1) / (iterations + 1), 4),
        "n_group": n_group,
        "n_rest": len(rest_risks),
        "iterations": iterations,
    }


def benjamini_hochberg(pvalues: dict[str, float]) -> dict[str, float]:
    """BH-adjusted p-values (monotonized), preserving keys."""
    if not pvalues:
        return {}
    ordered = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(ordered)
    adjusted: dict[str, float] = {}
    running_min = 1.0
    for rank_from_end, (key, p) in enumerate(reversed(ordered)):
        rank = m - rank_from_end  # 1-based rank in ascending order
        value = p * m / rank
        running_min = min(running_min, value)
        adjusted[key] = min(1.0, running_min)
    return adjusted
