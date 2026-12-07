"""Seed the source compliance registry (P1-31, docs/partners/access-matrix.md)

Revision ID: 0004_source_registry
Revises: 0003_api_idempotency
"""

from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0004_source_registry"
down_revision = "0003_api_idempotency"
branch_labels = None
depends_on = None

REVIEWED_AT = datetime(2026, 12, 7, tzinfo=timezone.utc)

ROWS = [
    {"key": "tmdb", "name": "TMDB", "kind": "api", "license_status": "open", "robots_policy": "api_terms", "tos_url": "https://www.themoviedb.org/terms-of-use", "rate_limit": {"requests_per_second": 40}, "allowed_paths": ["/3/movie/*/reviews", "/3/search/movie"], "enabled": True},
    {"key": "reddit", "name": "Reddit", "kind": "api", "license_status": "open", "robots_policy": "api_terms", "tos_url": "https://www.redditinc.com/policies/data-api-terms", "rate_limit": {"requests_per_minute": 100}, "allowed_paths": None, "enabled": True},
    {"key": "youtube", "name": "YouTube Data API", "kind": "api", "license_status": "open", "robots_policy": "api_terms", "tos_url": "https://developers.google.com/youtube/terms/developer-policies", "rate_limit": {"units_per_day": 10000}, "allowed_paths": ["/youtube/v3/*"], "enabled": True},
    {"key": "imdb", "name": "IMDb", "kind": "dataset", "license_status": "not_authorized", "robots_policy": "disallow", "tos_url": "https://www.imdb.com/conditions", "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "bookmyshow", "name": "BookMyShow", "kind": "partner", "license_status": "blocked", "robots_policy": "disallow", "tos_url": "https://in.bookmyshow.com/terms", "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "koimoi", "name": "Koimoi", "kind": "web", "license_status": "blocked", "robots_policy": "unknown", "tos_url": "https://www.koimoi.com/about-us/", "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "bollywood_hungama", "name": "Bollywood Hungama", "kind": "web", "license_status": "open", "robots_policy": "robots_txt", "tos_url": "https://www.bollywoodhungama.com/terms-of-use/", "rate_limit": {"requests_per_second": 1}, "allowed_paths": None, "enabled": True},
    {"key": "times_of_india", "name": "Times of India", "kind": "web", "license_status": "open", "robots_policy": "robots_txt", "tos_url": "https://timesofindia.indiatimes.com/terms.cms", "rate_limit": {"requests_per_second": 1}, "allowed_paths": None, "enabled": True},
    {"key": "letterboxd", "name": "Letterboxd", "kind": "web", "license_status": "not_authorized", "robots_policy": "disallow", "tos_url": "https://letterboxd.com/terms-of-use/", "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "rotten_tomatoes", "name": "Rotten Tomatoes", "kind": "dataset", "license_status": "not_authorized", "robots_policy": "disallow", "tos_url": "https://www.rottentomatoes.com/terms", "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "metacritic", "name": "Metacritic", "kind": "web", "license_status": "excluded", "robots_policy": "disallow", "tos_url": "https://www.metacritic.com/terms-of-use/", "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "douban", "name": "Douban", "kind": "api", "license_status": "excluded", "robots_policy": "disallow", "tos_url": None, "rate_limit": None, "allowed_paths": None, "enabled": False},
    {"key": "x_twitter", "name": "X (Twitter)", "kind": "api", "license_status": "open", "robots_policy": "api_terms", "tos_url": "https://developer.x.com/en/developer-terms", "rate_limit": None, "allowed_paths": None, "enabled": True},
]


def upgrade() -> None:
    rows = [
        {**row, "reviewed_by": "cineverity-team", "reviewed_at": REVIEWED_AT} for row in ROWS
    ]
    op.bulk_insert(
        sa.table(
            "sources",
            sa.column("key", sa.String()),
            sa.column("name", sa.String()),
            sa.column("kind", sa.String()),
            sa.column("license_status", sa.String()),
            sa.column("robots_policy", sa.String()),
            sa.column("tos_url", sa.String()),
            sa.column("rate_limit", sa.JSON()),
            sa.column("allowed_paths", sa.JSON()),
            sa.column("enabled", sa.Boolean()),
            sa.column("reviewed_by", sa.String()),
            sa.column("reviewed_at", sa.DateTime(timezone=True)),
        ),
        rows,
    )


def downgrade() -> None:
    keys = ", ".join("'" + row["key"] + "'" for row in ROWS)  # constant keys defined above
    op.execute(f"DELETE FROM sources WHERE key IN ({keys})")
