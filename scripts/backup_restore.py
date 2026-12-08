#!/usr/bin/env python3
"""Logical backup/restore for Cineverity (P4-05).

Portable fallback/peer to pg_dump: dumps every table to JSONL plus a
sha256 manifest, restores with FK checks suspended
(``session_replication_role=replica``, superuser required).

Usage:
    python scripts/backup_restore.py backup  --url postgresql+psycopg://... --out DIR
    python scripts/backup_restore.py restore --url postgresql+psycopg://... --in DIR
    python scripts/backup_restore.py verify  --url postgresql+psycopg://... --in DIR

For very large databases prefer pg_dump/pg_restore; this tool exists so
the drill runs anywhere the backend deps are installed.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import time
from pathlib import Path


def _connect(url: str):
    import psycopg

    return psycopg.connect(url.replace("postgresql+psycopg", "postgresql", 1).replace("postgres://", "postgresql://", 1))


def _encode(value):
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {"__bytes__": base64.b64encode(bytes(value)).decode()}
    if isinstance(value, dict) and set(value) == {"__bytes__"}:
        return value
    return value


def _decode(value):
    if isinstance(value, dict) and set(value) == {"__bytes__"}:
        return base64.b64decode(value["__bytes__"])
    if isinstance(value, (dict, list)):
        from psycopg.types.json import Jsonb

        return Jsonb(value)
    return value


def _tables(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
        )
        return [r[0] for r in cur.fetchall()]


def _columns(conn, table: str) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
            (table,),
        )
        return [r[0] for r in cur.fetchall()]


def backup(url: str, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"tables": {}, "created_by": "scripts/backup_restore.py"}
    started = time.monotonic()
    with _connect(url) as conn:
        for table in _tables(conn):
            cols = _columns(conn, table)
            path = out / f"{table}.jsonl"
            digest = hashlib.sha256()
            count = 0
            with conn.cursor() as cur, path.open("wb") as fh:
                cur.execute(f'SELECT {", ".join(chr(34)+c+chr(34) for c in cols)} FROM "{table}"')
                for row in cur.fetchall():
                    line = (json.dumps({c: _encode(v) for c, v in zip(cols, row)}, default=str) + "\n").encode()
                    fh.write(line)
                    digest.update(line)
                    count += 1
            manifest["tables"][table] = {"rows": count, "sha256": digest.hexdigest(), "columns": cols}
    manifest["seconds"] = round(time.monotonic() - started, 3)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def restore(url: str, src: Path) -> dict:
    manifest = json.loads((src / "manifest.json").read_text())
    started = time.monotonic()
    total = 0
    with _connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SET session_replication_role = replica")
        for table, info in manifest["tables"].items():
            cols = info["columns"]
            path = src / f"{table}.jsonl"
            rows = []
            for line in path.read_text().splitlines():
                if line.strip():
                    obj = json.loads(line)
                    rows.append([_decode(obj.get(c)) for c in cols])
            with conn.cursor() as cur:
                cur.execute(f'DELETE FROM "{table}"')
                if rows:
                    placeholders = ", ".join(["%s"] * len(cols))
                    collist = ", ".join(chr(34) + c + chr(34) for c in cols)
                    cur.executemany(f'INSERT INTO "{table}" ({collist}) VALUES ({placeholders})', rows)
            total += len(rows)
        with conn.cursor() as cur:
            cur.execute("SET session_replication_role = origin")
        conn.commit()
    return {"rows": total, "seconds": round(time.monotonic() - started, 3)}


def verify(url: str, src: Path) -> dict:
    manifest = json.loads((src / "manifest.json").read_text())
    result = {}
    with _connect(url) as conn:
        for table, info in manifest["tables"].items():
            with conn.cursor() as cur:
                cur.execute(f'SELECT count(*) FROM "{table}"')
                result[table] = {"expected": info["rows"], "actual": cur.fetchone()[0]}
    result["_all_match"] = all(v["expected"] == v["actual"] for v in result.values())
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("backup", "restore", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--url", required=True)
        p.add_argument("--out" if name == "backup" else "--in", dest="dest", required=True)
    args = parser.parse_args(argv)
    dest = Path(args.dest)
    if args.cmd == "backup":
        print(json.dumps(backup(args.url, dest), indent=2))
    elif args.cmd == "restore":
        print(json.dumps(restore(args.url, dest), indent=2))
    else:
        out = verify(args.url, dest)
        print(json.dumps(out, indent=2))
        return 0 if out.pop("_all_match") else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
