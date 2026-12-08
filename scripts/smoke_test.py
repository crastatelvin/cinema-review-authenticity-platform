#!/usr/bin/env python3
"""Post-deploy smoke tests (P4-06): run against a live deployment.

Checks: /health (DB), public /status shape, auth required on v1 runs,
run creation accepted (201 queued), metrics require auth.
Usage: python scripts/smoke_test.py --base http://127.0.0.1:8011 --api-key dev-key
"""

from __future__ import annotations

import argparse
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8011")
    parser.add_argument("--api-key", default="dev-key")
    args = parser.parse_args()
    headers = {"x-api-key": args.api_key}
    failures = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        if not ok:
            failures.append(name)

    with httpx.Client(base_url=args.base, timeout=30.0) as client:
        health = client.get("/health")
        check("health 200 + db ok", health.status_code == 200 and health.json().get("checks", {}).get("database") == "ok", health.text[:120])

        status = client.get("/api/v1/status")
        body = status.json() if status.status_code == 200 else {}
        check("status shape", status.status_code == 200 and set(body.get("components", {})) == {"database", "redis", "worker"}, status.text[:120])

        unauth = client.get("/api/v1/runs")
        check("runs requires auth", unauth.status_code == 401, str(unauth.status_code))

        created = client.post(
            "/api/v1/runs", headers=headers,
            json={"query": "https://en.wikipedia.org/wiki/Jawan_(2023_film)"},
        )
        check("create run 201 queued", created.status_code == 201 and created.json().get("status") == "queued", created.text[:160])

        metrics_anon = client.get("/metrics")
        check("metrics requires auth", metrics_anon.status_code == 401, str(metrics_anon.status_code))
        metrics = client.get("/metrics", headers=headers)
        check("metrics exposes run counter", metrics.status_code == 200 and "cineverity_run_terminal" in metrics.text)

    print(f"\n{len(failures)} failure(s)" if failures else "\nall smoke checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
