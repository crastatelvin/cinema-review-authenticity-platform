"""P2-10: coordination graph detection + 10k performance."""

import random
import time
from datetime import datetime, timedelta, timezone

from app.engine.aggregation import aggregate_run
from app.engine.coordination_graph import build_coordination_graph

BASE = datetime(2023, 12, 1, tzinfo=timezone.utc)
RARE_PHRASE = "the lighthouse keeper wept silently at dawn"


def _row(author, text, minutes=0, language="en"):
    return {
        "platform": "tmdb",
        "text": text,
        "author_hash": author,
        "language": language,
        "posted_at": BASE + timedelta(minutes=minutes),
        "timestamp_precision": "exact",
        "rating": 8.0,
        "signals": {"S1": 0.2, "S2": 0.0, "S3": 0.0},
    }


def test_ring_sharing_rare_phrase_is_one_component():
    rows = []
    for i in range(6):
        rows.append(
            _row(f"ring{i}", f"My evening ended with {RARE_PHRASE} scene number {i} tonight", minutes=60 * i)
        )
    for i in range(6):
        rows.append(_row(f"solo{i}", f"An unrelated measured take on craft number {i} with specific words", minutes=30 * i))
    graph = build_coordination_graph(rows)
    assert graph["available"] is True
    assert graph["largest_component_size"] >= 6
    assert graph["value"] > 0.1


def test_co_bursting_authors_link():
    rows = []
    for i in range(5):
        rows.append(_row(f"burst{i}", f"Distinct review wording variant {i} about cinematography craft", minutes=i))
    for i in range(5):
        rows.append(_row(f"calm{i}", f"Completely separate commentary piece {i} regarding editing choices", minutes=600 + i))
    graph = build_coordination_graph(rows)
    sizes = sorted((c["size"] for c in graph["components"]), reverse=True)
    assert sizes and sizes[0] >= 5


def test_aggregation_s12_present():
    rows = []
    for i in range(30):
        rows.append(_row(f"ring{i % 6}", f"My evening ended with {RARE_PHRASE} scene {i} tonight", minutes=i))
    result = aggregate_run(rows, bootstrap_iterations=20)
    assert result["platforms"]["tmdb"]["signals"]["S12"] is not None


def test_10k_graph_build_under_10s():
    rng = random.Random(11)
    topics = [
        "the cinematography during night sequences felt dreamlike and intimate",
        "performances across the ensemble were committed despite uneven writing",
        "the background score lifts ordinary scenes into something memorable",
        "editing choices in the second half occasionally undermine built tension",
        "production design recreates a period city with convincing sensory detail",
    ]
    rows = []
    for i in range(10000):
        rows.append(
            _row(
                f"user-{rng.randrange(3000)}",
                f"{rng.choice(topics)} note {i} section {i % 41}",
                minutes=rng.randrange(0, 10080),
            )
        )
    start = time.perf_counter()
    graph = build_coordination_graph(rows)
    elapsed = time.perf_counter() - start
    print(f"\n10k coordination graph elapsed={elapsed:.1f}s value={graph['value']}")
    assert graph["available"] is True
    assert elapsed < 10
