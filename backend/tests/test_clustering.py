"""P2-06: MinHash clustering correctness + 10k performance + persistence."""

import random
import time

from app.db.models import Cluster, Review, ReviewSignal, Run, Title
from app.engine.clustering import cluster_reviews
from app.scrapers.base import NormalizedReview
from app.services import run_execution

BASE = (
    "the interval block sequence in this film was staged with remarkable "
    "precision and the crowd response in the hall was absolutely electric"
)


def test_near_duplicates_cluster_together():
    texts = [
        BASE,
        "the interval block sequence in this film was staged with great precision and the crowd absolutely loved it",
        "A quiet character study about a lighthouse keeper and his daughter",
        "the interval block sequence in this film was staged with remarkable precision and the crowd response in the hall was absolutely electric",
    ]
    # Text-only (MinHash/Jaccard): exact copy clusters, loose paraphrase does not.
    clusters = cluster_reviews(texts)
    assert len(clusters) == 1
    assert set(clusters[0].indices) == {0, 3}
    # With embeddings, the paraphrase joins via the cosine path.
    shared = [1.0] + [0.0] * 383
    other = [0.0, 1.0] + [0.0] * 382
    vectors = [shared, shared, other, shared]
    with_vectors = cluster_reviews(texts, embedding_vectors=vectors)
    assert len(with_vectors) == 1
    assert set(with_vectors[0].indices) == {0, 1, 3}


def test_unrelated_texts_do_not_cluster():
    texts = [
        "Quantum computing advances accelerate error correction research worldwide",
        "Local farmers markets report record weekend footfall across the district",
        "The central bank held interest rates steady amid rising inflation concerns",
    ]
    assert cluster_reviews(texts) == []


def test_10k_reviews_cluster_under_60s():
    rng = random.Random(7)
    topics = [
        "the cinematography during night sequences felt dreamlike and intimate",
        "performances across the ensemble were committed despite uneven writing",
        "the background score lifts ordinary scenes into something memorable",
        "editing choices in the second half occasionally undermine the tension built",
        "production design recreates a period city with convincing sensory detail",
        "dialogue lands sharply in the confrontations between the two brothers",
    ]
    texts = []
    planted_pairs = []
    for i in range(9800):
        texts.append(f"{rng.choice(topics)} observation {i} from section {i % 37} marker {i}")
    for p in range(200):
        base_idx = rng.randrange(len(texts))
        original = texts[base_idx]
        # Near-duplicate: drop only the trailing token (keeps Jaccard >= 0.8).
        texts.append(" ".join(original.split()[:-1]))
        planted_pairs.append((base_idx, len(texts) - 1))
    assert len(texts) == 10000

    start = time.perf_counter()
    clusters = cluster_reviews(texts)
    elapsed = time.perf_counter() - start
    print(f"\n10k clustering elapsed={elapsed:.1f}s clusters={len(clusters)}")
    assert elapsed < 60

    clustered = {idx for cluster in clusters for idx in cluster.indices}
    found = sum(1 for a, b in planted_pairs if a in clustered and b in clustered)
    assert found >= int(0.9 * len(planted_pairs)), f"only {found}/200 planted pairs clustered"


class _StubSource:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(platform="tmdb", text=BASE, source_url="https://example.com/1"),
            NormalizedReview(
                platform="tmdb",
                text="the interval block sequence in this film was staged with great precision and the crowd absolutely loved it",
                source_url="https://example.com/2",
            ),
            NormalizedReview(platform="tmdb", text="A quiet character study about a lighthouse keeper and his daughter", source_url="https://example.com/3"),
        ]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_executor_persists_clusters(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _StubSource if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        title = Title(name="Cluster Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Cluster Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        clusters = db.query(Cluster).filter(Cluster.run_id == run_id).all()
        assert len(clusters) == 1 and clusters[0].size == 2
        reviews = db.query(Review).filter(Review.run_id == run_id).all()
        clustered = [r for r in reviews if r.cluster_id == clusters[0].id]
        assert len(clustered) == 2
        s2 = (
            db.query(ReviewSignal)
            .filter(ReviewSignal.review_id == clustered[0].id, ReviewSignal.signal == "S2")
            .one()
        )
        assert s2.value == 1.0
        assert s2.evidence["cluster_size"] == 2
        assert db.get(Run, run_id).stats["persisted"]["clusters_written"] == 1
