"""S12 coordination graph (P2-10, plan §9).

Authors are nodes. Edges link authors who (a) reuse a rare phrase
(word 3-gram shingle appearing in 2..max(10, 0.5%) of reviews across
>= 2 authors) or (b) post within the same 10-minute window in the same
language. Connected components summarize coordination rings; the
signal value combines the largest component's size and density.
Aggregate reporting only — never individual accusations.
"""

from __future__ import annotations

from collections import defaultdict

COBURST_WINDOW_SECONDS = 600
MAX_AUTHORS_PER_SHINGLE = 20
MAX_AUTHORS_PER_WINDOW = 20


def _shingles(text: str) -> set[str]:
    tokens = (text or "").lower().split()
    if len(tokens) < 3:
        return {" ".join(tokens)} if tokens else set()
    return {" ".join(tokens[i : i + 3]) for i in range(len(tokens) - 2)}


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        parent = self.parent.setdefault(x, x)
        if parent != x:
            self.parent[x] = self.find(parent)
            return self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def build_coordination_graph(rows: list[dict]) -> dict:
    authored = [r for r in rows if r.get("author_hash")]
    if len(authored) < 10:
        return {"available": False, "value": None, "components": []}

    union_find = _UnionFind()
    edges: set[tuple[str, str]] = set()

    def link(a: str, b: str) -> None:
        if a == b:
            return
        edges.add((a, b) if a < b else (b, a))
        union_find.union(a, b)

    # (a) Rare shared phrases.
    max_df = max(10, int(0.005 * len(authored)))
    shingle_authors: dict[str, set[str]] = defaultdict(set)
    for row in authored:
        author = row["author_hash"]
        union_find.find(author)
        for shingle in _shingles(row.get("text") or ""):
            shingle_authors[shingle].add(author)
    for authors in shingle_authors.values():
        if 2 <= len(authors) <= MAX_AUTHORS_PER_SHINGLE:
            ordered = sorted(authors)
            for i in range(len(ordered)):
                for j in range(i + 1, len(ordered)):
                    link(ordered[i], ordered[j])

    # (b) Co-bursting: same language, within 10 minutes.
    timed = sorted(
        (r for r in authored if r.get("posted_at") is not None),
        key=lambda r: r["posted_at"],
    )
    for i, row in enumerate(timed):
        window_authors = {row["author_hash"]}
        for other in timed[i + 1:]:
            delta = (other["posted_at"] - row["posted_at"]).total_seconds()
            if delta > COBURST_WINDOW_SECONDS:
                break
            if other.get("language") == row.get("language"):
                window_authors.add(other["author_hash"])
            if len(window_authors) > MAX_AUTHORS_PER_WINDOW:
                break
        ordered = sorted(window_authors)
        for a in ordered:
            for b in ordered:
                if a < b:
                    link(a, b)

    groups: dict[str, list[str]] = defaultdict(list)
    for author in list(union_find.parent):
        groups[union_find.find(author)].append(author)

    components = []
    for members in groups.values():
        if len(members) < 2:
            continue
        member_set = set(members)
        internal_edges = sum(1 for a, b in edges if a in member_set and b in member_set)
        possible = len(members) * (len(members) - 1) // 2
        density = internal_edges / possible if possible else 0.0
        components.append(
            {
                "authors": sorted(members),
                "size": len(members),
                "edges": internal_edges,
                "density": round(density, 4),
            }
        )
    components.sort(key=lambda c: -c["size"])

    if components:
        largest = components[0]
        value = min(1.0, largest["size"] / 20) * largest["density"]
    else:
        value = 0.0
    return {
        "available": True,
        "value": round(value, 4),
        "components": [
            {"size": c["size"], "edges": c["edges"], "density": c["density"]} for c in components[:10]
        ],
        "largest_component_size": components[0]["size"] if components else 0,
    }


def coordination_value(rows: list[dict]) -> float | None:
    graph = build_coordination_graph(rows)
    return graph["value"] if graph["available"] else None
