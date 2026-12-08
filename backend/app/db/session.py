from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


# Pool sized for concurrent API handlers across uvicorn workers (P4-02):
# 20+20 per process (2 workers in the P4-02 load test = <=80 connections,
# under the usual Postgres max_connections=100) while giving sync handlers
# headroom for short nested sessions (auth lookup inside a request session).
engine = create_engine(
    settings.database_url,
    future=True,
    pool_size=20,
    max_overflow=20,
    pool_timeout=15,
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
