"""P1-31: compliance registry seeded by migration; seeder is idempotent."""

from app.db.models import Source
from app.db.seed_sources import SOURCE_REGISTRY, seed_sources


def test_migration_seeded_registry(factory):
    with factory() as db:
        rows = {s.key: s for s in db.query(Source).all()}
    assert len(rows) >= 13
    assert rows["bookmyshow"].license_status == "blocked"
    assert rows["bookmyshow"].enabled is False
    assert rows["imdb"].license_status == "not_authorized"
    assert rows["tmdb"].license_status == "open"
    assert rows["tmdb"].enabled is True
    assert rows["metacritic"].license_status == "excluded"


def test_seed_sources_is_idempotent(factory):
    with factory() as db:
        before = db.query(Source).count()
        written = seed_sources(db)
        after = db.query(Source).count()
    assert written == len(SOURCE_REGISTRY)
    assert after == before
