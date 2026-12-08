"""Datasets API (P3-09): snapshots + JSONL/Parquet export."""

from __future__ import annotations

import io
import json

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel

from app.core.problems import problem
from app.db.models import Dataset, Run
from app.db.session import SessionLocal
from app.security import get_current_user
from app.services.datasets import create_snapshot, dataset_items
from app.services.org_service import primary_org_id, user_role

router = APIRouter(prefix="/api/v1/datasets", tags=["v1-datasets"])

def _csv_safe(value):
    """Neutralise spreadsheet formula injection (P4-01)."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value




class CreateIn(BaseModel):
    run_id: int
    name: str
    version: str = "v1"
    description: str | None = None


def _render(row: Dataset) -> dict:
    return {
        "id": row.id,
        "org_id": row.org_id,
        "name": row.name,
        "version": row.version,
        "doi": row.doi,
        "manifest": row.manifest,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.post("", status_code=201)
def create(payload: CreateIn, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to create datasets.", instance="/api/v1/datasets")
    with SessionLocal() as db:
        run = db.get(Run, payload.run_id)
        if run is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {payload.run_id}.", instance="/api/v1/datasets")
        org_id = run.org_id or primary_org_id(db, user.id)
        if run.org_id is not None and user_role(db, user.id, run.org_id) is None:
            return problem(404, "RUN_NOT_FOUND", f"No run with id {payload.run_id}.", instance="/api/v1/datasets")
        dataset = create_snapshot(
            db,
            org_id=org_id,
            user_id=user.id,
            run_id=payload.run_id,
            name=payload.name,
            version=payload.version,
            description=payload.description,
        )
        return _render(dataset)


@router.get("")
def list_datasets(user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to list datasets.", instance="/api/v1/datasets")
    with SessionLocal() as db:
        org_id = primary_org_id(db, user.id)
        if org_id is None:
            return {"datasets": []}
        rows = (
            db.query(Dataset)
            .filter(Dataset.org_id == org_id)
            .order_by(Dataset.id.desc())
            .limit(100)
            .all()
        )
        return {"datasets": [_render(r) for r in rows]}


@router.get("/{dataset_id}")
def get_dataset(dataset_id: int, user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to view datasets.", instance="/api/v1/datasets")
    with SessionLocal() as db:
        row = db.get(Dataset, dataset_id)
        if row is None or (row.org_id is not None and user_role(db, user.id, row.org_id) is None):
            return problem(404, "DATASET_NOT_FOUND", f"No dataset with id {dataset_id}.", instance=f"/api/v1/datasets/{dataset_id}")
        return _render(row)


@router.get("/{dataset_id}/export")
def export_dataset(dataset_id: int, format: str = "jsonl", user=Depends(get_current_user)):
    if user is None:
        return problem(401, "SESSION_REQUIRED", "Sign in to export datasets.", instance="/api/v1/datasets")
    if format not in {"jsonl", "parquet", "csv"}:
        return problem(400, "UNSUPPORTED_FORMAT", f"Format {format!r} unavailable; use jsonl, parquet, or csv.", instance=f"/api/v1/datasets/{dataset_id}/export")
    with SessionLocal() as db:
        row = db.get(Dataset, dataset_id)
        if row is None or (row.org_id is not None and user_role(db, user.id, row.org_id) is None):
            return problem(404, "DATASET_NOT_FOUND", f"No dataset with id {dataset_id}.", instance=f"/api/v1/datasets/{dataset_id}/export")
        items = dataset_items(db, dataset_id)
    if format == "jsonl":
        body = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items)
        return Response(content=body, media_type="application/x-ndjson", headers={"Content-Disposition": f'attachment; filename="dataset-{dataset_id}.jsonl"'})
    if format == "parquet":
        import pyarrow as pa
        import pyarrow.parquet as pq

        columns = {
            "review_id": [i.get("review_id") for i in items],
            "platform": [i.get("platform") for i in items],
            "language": [i.get("language") for i in items],
            "rating": [i.get("rating") for i in items],
            "text": [i.get("text") for i in items],
        }
        sink = io.BytesIO()
        pq.write_table(pa.table(columns), sink)
        return Response(content=sink.getvalue(), media_type="application/vnd.apache.parquet", headers={"Content-Disposition": f'attachment; filename="dataset-{dataset_id}.parquet"'})
    import csv as _csv

    buffer = io.StringIO()
    writer = _csv.writer(buffer)
    writer.writerow(["review_id", "platform", "language", "rating", "text"])
    for item in items:
        writer.writerow([_csv_safe(item.get("review_id")), _csv_safe(item.get("platform")), _csv_safe(item.get("language")), _csv_safe(item.get("rating")), _csv_safe(item.get("text"))])
    return Response(content=buffer.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="dataset-{dataset_id}.csv"'})
