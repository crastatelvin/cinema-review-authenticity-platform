"""Near-duplicate clustering at scale (P2-06, plan §9 S2).

MinHash (64 permutations over word 3-gram shingles) with LSH banding
(16 bands x 4 rows) generates candidate pairs; pairs verify by true
Jaccard >= 0.8 or embedding cosine >= 0.92. Union-find merges verified
pairs into clusters. Deterministic (fixed hash seeds), no network.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

NUM_PERMUTATIONS = 64
BANDS = 16
ROWS_PER_BAND = NUM_PERMUTATIONS // BANDS
JACCARD_THRESHOLD = 0.8
COSINE_THRESHOLD = 0.92

_PRIME = (1 << 61) - 1
_SEEDS = [((i * 2654435761) % _PRIME, (i * 40503 + 12345) % _PRIME) for i in range(NUM_PERMUTATIONS)]


@dataclass
class ClusterResult:
    indices: list[int]
    method: str
    cohesion: float
    representative_index: int


def _shingles(text: str) -> set[int]:
    tokens = text.lower().split()
    if len(tokens) < 3:
        grams = [" ".join(tokens)] if tokens else []
    else:
        grams = [" ".join(tokens[i : i + 3]) for i in range(len(tokens) - 2)]
    hashes = set()
    for gram in grams:
        digest = hashlib.md5(gram.encode()).digest()
        hashes.add(int.from_bytes(digest[:8], "little") % _PRIME)
    return hashes


def _signature(shingles: set[int]) -> tuple[int, ...]:
    if not shingles:
        return tuple(_PRIME for _ in range(NUM_PERMUTATIONS))
    try:
        import numpy as np

        values = np.asarray(sorted(shingles), dtype=np.int64)
        seeds = np.asarray(_SEEDS, dtype=np.int64)
        hashed = (seeds[:, 0:1] * values[None, :] + seeds[:, 1:2]) % _PRIME
        return tuple(int(v) for v in hashed.min(axis=1))
    except Exception:
        values = list(shingles)
        return tuple(min((a * h + b) % _PRIME for h in values) for a, b in _SEEDS)


def _jaccard(a: set[int], b: set[int]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def cluster_reviews(
    texts: list[str],
    embedding_vectors: list[list[float]] | None = None,
    jaccard_threshold: float = JACCARD_THRESHOLD,
    cosine_threshold: float = COSINE_THRESHOLD,
) -> list[ClusterResult]:
    """Cluster near-duplicate reviews. Returns clusters of size >= 2."""
    n = len(texts)
    if n < 2:
        return []
    shingle_sets = [_shingles(t) for t in texts]
    signatures = [_signature(s) for s in shingle_sets]

    # LSH banding -> candidate pairs.
    buckets: dict[tuple[int, tuple[int, ...]], list[int]] = {}
    for idx, signature in enumerate(signatures):
        for band in range(BANDS):
            key = (band, signature[band * ROWS_PER_BAND : (band + 1) * ROWS_PER_BAND])
            buckets.setdefault(key, []).append(idx)

    candidates: set[tuple[int, int]] = set()
    for members in buckets.values():
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                candidates.add((a, b) if a < b else (b, a))

    # Also verify exact-text pairs that MinHash might miss on tiny texts.
    by_text: dict[str, list[int]] = {}
    for idx, text in enumerate(texts):
        by_text.setdefault(" ".join(text.lower().split()), []).append(idx)
    for members in by_text.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                candidates.add((members[i], members[j]))

    vectors = None
    if embedding_vectors:
        try:
            import numpy as np

            matrix = np.asarray(embedding_vectors, dtype=np.float64)
            norms = np.linalg.norm(matrix, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            vectors = matrix / norms
        except Exception:
            vectors = None

    union_find = _UnionFind(n)
    verified_pairs: list[tuple[int, int, float]] = []
    for a, b in sorted(candidates):
        jaccard = _jaccard(shingle_sets[a], shingle_sets[b])
        cosine = float(vectors[a] @ vectors[b]) if vectors is not None else None
        if jaccard >= jaccard_threshold or (cosine is not None and cosine >= cosine_threshold):
            union_find.union(a, b)
            verified_pairs.append((a, b, max(jaccard, cosine or 0.0)))

    groups: dict[int, list[int]] = {}
    for idx in range(n):
        groups.setdefault(union_find.find(idx), []).append(idx)

    clusters: list[ClusterResult] = []
    pair_scores = {(a, b): score for a, b, score in verified_pairs}
    for members in groups.values():
        if len(members) < 2:
            continue
        scores = [
            pair_scores[(min(a, b), max(a, b))]
            for i, a in enumerate(members)
            for b in members[i + 1 :]
            if (min(a, b), max(a, b)) in pair_scores
        ]
        cohesion = round(sum(scores) / len(scores), 4) if scores else 0.0
        clusters.append(
            ClusterResult(
                indices=sorted(members),
                method="minhash+cosine" if vectors is not None else "minhash",
                cohesion=cohesion,
                representative_index=sorted(members)[0],
            )
        )
    clusters.sort(key=lambda c: (-len(c.indices), c.indices[0]))
    return clusters
