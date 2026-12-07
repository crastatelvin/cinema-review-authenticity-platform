"""schema v2: titles/releases, runs pipeline, sources registry,
per-review signals/flags/clusters, baselines, versioned run scores (P1-01)

Additive migration: v1 tables (movies, analysis_jobs, platform_reports)
are left untouched; callers migrate in P1-02/P1-05. Reports, corrections,
datasets, annotations, model registry, webhooks and idempotency tables
arrive with their phases (P2/P3). Existing naive-datetime columns are
converted under P1-34, not here.

Revision ID: 0002_schema_v2
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_schema_v2"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "titles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tmdb_id", sa.Integer(), nullable=True),
        sa.Column("imdb_id", sa.String(length=16), nullable=True),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("original_name", sa.String(length=256), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("original_language", sa.String(length=8), nullable=True),
        sa.Column("countries", sa.JSON(), nullable=True),
        sa.Column("runtime", sa.Integer(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_titles_tmdb_id", "titles", ["tmdb_id"], unique=True)
    op.create_index("ix_titles_imdb_id", "titles", ["imdb_id"], unique=True)
    op.create_index("ix_titles_name", "titles", ["name"])
    op.create_index("ix_titles_year", "titles", ["year"])

    op.create_table(
        "title_releases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("region", sa.String(length=8), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("release_date", sa.Date(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_title_releases_title_id", "title_releases", ["title_id"])
    op.create_index("ix_title_releases_release_date", "title_releases", ["release_date"])

    op.create_table(
        "runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=True),
        sa.Column("input_type", sa.String(length=16), nullable=False),
        sa.Column("input_value", sa.String(length=1024), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=True),
        sa.Column("code_version", sa.String(length=64), nullable=True),
        sa.Column("model_version_id", sa.Integer(), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("started_at", TZ, nullable=True),
        sa.Column("finished_at", TZ, nullable=True),
        sa.Column("stats", sa.JSON(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_runs_project_id", "runs", ["project_id"])
    op.create_index("ix_runs_title_id", "runs", ["title_id"])
    op.create_index("ix_runs_status", "runs", ["status"])

    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("license_status", sa.String(length=32), nullable=False),
        sa.Column("robots_policy", sa.String(length=32), nullable=False),
        sa.Column("tos_url", sa.String(length=512), nullable=True),
        sa.Column("rate_limit", sa.JSON(), nullable=True),
        sa.Column("allowed_paths", sa.JSON(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("reviewed_by", sa.String(length=128), nullable=True),
        sa.Column("reviewed_at", TZ, nullable=True),
    )
    op.create_index("ix_sources_key", "sources", ["key"], unique=True)

    op.create_table(
        "run_stages",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("source_key", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", TZ, nullable=True),
        sa.Column("finished_at", TZ, nullable=True),
        sa.Column("counts", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
    )
    op.create_index("ix_run_stages_run_id", "run_stages", ["run_id"])
    op.create_index("ix_run_stages_stage", "run_stages", ["stage"])

    op.create_table(
        "run_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", TZ, nullable=False),
        sa.UniqueConstraint("run_id", "seq", name="uq_run_events_run_seq"),
    )
    op.create_index("ix_run_events_run_id", "run_events", ["run_id"])

    op.create_table(
        "clusters",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=True),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("cohesion", sa.Float(), nullable=True),
        sa.Column("representative_review_id", sa.Integer(), sa.ForeignKey("reviews.id"), nullable=True),
        sa.Column("meta", sa.JSON(), nullable=True),
    )
    op.create_index("ix_clusters_run_id", "clusters", ["run_id"])

    op.create_table(
        "review_signals",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id"), nullable=False),
        sa.Column("signal", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=True),
        sa.Column("model_version", sa.String(length=64), nullable=True),
        sa.UniqueConstraint("review_id", "signal", "model_version", name="uq_review_signals"),
    )
    op.create_index("ix_review_signals_review_id", "review_signals", ["review_id"])
    op.create_index("ix_review_signals_signal", "review_signals", ["signal"])

    op.create_table(
        "review_flags",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id"), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=True),
    )
    op.create_index("ix_review_flags_review_id", "review_flags", ["review_id"])
    op.create_index("ix_review_flags_code", "review_flags", ["code"])

    op.create_table(
        "baselines",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("dimension", sa.String(length=32), nullable=False),
        sa.Column("cohort_key", sa.String(length=128), nullable=False),
        sa.Column("metric", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("n", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("computed_at", TZ, nullable=False),
        sa.UniqueConstraint("dimension", "cohort_key", "metric", "version", name="uq_baselines"),
    )

    op.create_table(
        "run_scores",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column("model_version_id", sa.Integer(), nullable=True),
        sa.Column("weights_version", sa.String(length=64), nullable=False),
        sa.Column("risk_overall", sa.Float(), nullable=False),
        sa.Column("ci_low", sa.Float(), nullable=True),
        sa.Column("ci_high", sa.Float(), nullable=True),
        sa.Column("computed_at", TZ, nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.CheckConstraint("risk_overall BETWEEN 0 AND 100", name="ck_run_scores_risk_range"),
    )
    op.create_index("ix_run_scores_run_id", "run_scores", ["run_id"])
    op.execute(
        "CREATE UNIQUE INDEX uq_run_scores_current ON run_scores (run_id) WHERE is_current"
    )

    # --- reviews: additive v2 columns -------------------------------------
    op.add_column("reviews", sa.Column("run_id", sa.Integer(), sa.ForeignKey("runs.id"), nullable=True))
    op.add_column("reviews", sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id"), nullable=True))
    op.add_column("reviews", sa.Column("external_id", sa.String(length=256), nullable=True))
    op.add_column("reviews", sa.Column("identity_key", sa.String(length=64), nullable=True))
    op.add_column("reviews", sa.Column("content_hash", sa.String(length=64), nullable=True))
    op.add_column("reviews", sa.Column("author_hash", sa.String(length=64), nullable=True))
    op.add_column("reviews", sa.Column("script", sa.String(length=32), nullable=True))
    op.add_column("reviews", sa.Column("rating_scale", sa.String(length=16), nullable=True))
    op.add_column("reviews", sa.Column("verified", sa.Boolean(), nullable=True))
    op.add_column("reviews", sa.Column("city", sa.String(length=128), nullable=True))
    op.add_column("reviews", sa.Column("cluster_id", sa.BigInteger(), sa.ForeignKey("clusters.id"), nullable=True))
    op.add_column("reviews", sa.Column("first_seen_at", TZ, nullable=True))
    op.add_column("reviews", sa.Column("last_seen_at", TZ, nullable=True))
    op.add_column(
        "reviews",
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("reviews", sa.Column("release_relative_hours", sa.Float(), nullable=True))
    op.add_column("reviews", sa.Column("release_basis", sa.String(length=64), nullable=True))
    op.add_column("reviews", sa.Column("timestamp_precision", sa.String(length=16), nullable=True))
    op.create_unique_constraint(
        "uq_reviews_run_source_external", "reviews", ["run_id", "source_id", "external_id"]
    )
    op.create_index("ix_reviews_run_id", "reviews", ["run_id"])
    op.create_index("ix_reviews_source_id", "reviews", ["source_id"])
    op.create_index("ix_reviews_identity_key", "reviews", ["identity_key"])
    op.create_index("ix_reviews_author_hash", "reviews", ["author_hash"])
    op.create_index("ix_reviews_cluster_id", "reviews", ["cluster_id"])

    # Vector similarity index for S2 clustering (plan §5.2).
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_review_embeddings_hnsw "
        "ON review_embeddings USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_review_embeddings_hnsw")
    op.drop_index("ix_reviews_cluster_id", table_name="reviews")
    op.drop_index("ix_reviews_author_hash", table_name="reviews")
    op.drop_index("ix_reviews_identity_key", table_name="reviews")
    op.drop_index("ix_reviews_source_id", table_name="reviews")
    op.drop_index("ix_reviews_run_id", table_name="reviews")
    op.drop_constraint("uq_reviews_run_source_external", "reviews", type_="unique")
    op.drop_column("reviews", "timestamp_precision")
    op.drop_column("reviews", "release_basis")
    op.drop_column("reviews", "release_relative_hours")
    op.drop_column("reviews", "is_deleted")
    op.drop_column("reviews", "last_seen_at")
    op.drop_column("reviews", "first_seen_at")
    op.drop_column("reviews", "cluster_id")
    op.drop_column("reviews", "city")
    op.drop_column("reviews", "verified")
    op.drop_column("reviews", "rating_scale")
    op.drop_column("reviews", "script")
    op.drop_column("reviews", "author_hash")
    op.drop_column("reviews", "content_hash")
    op.drop_column("reviews", "identity_key")
    op.drop_column("reviews", "external_id")
    op.drop_column("reviews", "source_id")
    op.drop_column("reviews", "run_id")

    op.execute("DROP INDEX IF EXISTS uq_run_scores_current")
    op.drop_table("run_scores")
    op.drop_table("baselines")
    op.drop_index("ix_review_flags_code", table_name="review_flags")
    op.drop_index("ix_review_flags_review_id", table_name="review_flags")
    op.drop_table("review_flags")
    op.drop_index("ix_review_signals_signal", table_name="review_signals")
    op.drop_index("ix_review_signals_review_id", table_name="review_signals")
    op.drop_table("review_signals")
    op.drop_index("ix_clusters_run_id", table_name="clusters")
    op.drop_table("clusters")
    op.drop_index("ix_run_events_run_id", table_name="run_events")
    op.drop_table("run_events")
    op.drop_index("ix_run_stages_stage", table_name="run_stages")
    op.drop_index("ix_run_stages_run_id", table_name="run_stages")
    op.drop_table("run_stages")
    op.drop_index("ix_sources_key", table_name="sources")
    op.drop_table("sources")
    op.drop_index("ix_runs_status", table_name="runs")
    op.drop_index("ix_runs_title_id", table_name="runs")
    op.drop_index("ix_runs_project_id", table_name="runs")
    op.drop_table("runs")
    op.drop_index("ix_title_releases_release_date", table_name="title_releases")
    op.drop_index("ix_title_releases_title_id", table_name="title_releases")
    op.drop_table("title_releases")
    op.drop_index("ix_titles_year", table_name="titles")
    op.drop_index("ix_titles_name", table_name="titles")
    op.drop_index("ix_titles_imdb_id", table_name="titles")
    op.drop_index("ix_titles_tmdb_id", table_name="titles")
    op.drop_table("titles")
