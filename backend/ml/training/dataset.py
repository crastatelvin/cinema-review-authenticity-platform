"""Training dataset builders (P2-02).

Sources:
- synthetic corpus JSONL (tests/corpus/synthetic_india.jsonl) with
  generator labels mapped: organic/pre_release_burst -> 0,
  template_spam/duplicate_campaign/rating_mismatch -> 1.
- annotations table exports (human labels, P2-01) once they exist.
"""

from __future__ import annotations

import json
from pathlib import Path

DECEPTIVE_LABELS = {"template_spam", "duplicate_campaign", "rating_mismatch"}


def load_corpus(path: str | Path) -> list[dict]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows.append(
            {
                "text": item["text"],
                "label": 1 if item["label"] in DECEPTIVE_LABELS else 0,
                "source_label": item["label"],
                "title_key": item.get("title_key") or "unknown",
                "language": item.get("language", "en"),
                "rating": item.get("rating"),
                "posted_offset_hours": item.get("posted_offset_hours", 0.0),
            }
        )
    return rows


def load_annotations(rows: list[dict]) -> list[dict]:
    """Map annotation records ({text,label,title_key,...}) to training rows.

    Uncertain labels are dropped (they are adjudication queue, not
    training signal).
    """
    mapped = []
    for row in rows:
        if row["label"] == "uncertain":
            continue
        mapped.append(
            {
                "text": row["text"],
                "label": 1 if row["label"] == "deceptive" else 0,
                "source_label": row["label"],
                "title_key": row.get("title_key") or "unknown",
                "language": row.get("language", "en"),
                "rating": row.get("rating"),
                "posted_offset_hours": row.get("posted_offset_hours", 0.0),
            }
        )
    return mapped
