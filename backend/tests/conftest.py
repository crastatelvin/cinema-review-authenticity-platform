"""Shared test fixtures (extracted from per-file copies).

``db_factory`` / ``test_session_factory`` build a fresh database from
real migrations (create_all cannot sort the clusters<->reviews FK
cycle; migrations create in dependency-safe order) and yield a
sessionmaker. Module-scoped: one rebuilt DB per test module.
"""

import os
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/cineverity_test",
)


def _build_factory():
    admin_url = TEST_DB_URL.rsplit("/", 1)[0] + "/postgres"
    db_name = TEST_DB_URL.rsplit("/", 1)[1]
    with psycopg.connect(admin_url.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{db_name}"')
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    command.upgrade(cfg, "head")
    engine = create_engine(TEST_DB_URL)
    return sessionmaker(bind=engine), engine


@pytest.fixture(scope="module")
def db_factory():
    factory, engine = _build_factory()
    yield factory
    engine.dispose()


@pytest.fixture(scope="module")
def factory(db_factory):
    """Alias used by most suites."""
    return db_factory


@pytest.fixture(scope="module")
def test_session_factory(db_factory):
    """Alias used by test_v1_api.py."""
    return db_factory
