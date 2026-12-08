#!/usr/bin/env python3
"""Concurrent load test for the Cineverity API (P4-02).

Hits read endpoints (status/health/runs list) and the write endpoint
(run creation, which enqueues async work) with N concurrent clients and
reports latency percentiles per class against the §16.1 SLOs
(read p95 < 300ms, write p95 < 500ms).

Usage:
    python scripts/load_test.py --base http://127.0.0.1:8011 \
        --concurrency 50 --requests-per-client 20 --api-key dev-key
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time

import httpx


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round(pct / 100 * len(ordered))))
    return ordered[idx]


async def _timed(client: httpx.AsyncClient, method: str, url: str, **kw) -> tuple[str, float, int]:
    started = time.perf_counter()
    try:
        resp = await client.request(method, url, **kw)
        return method, (time.perf_counter() - started) * 1000, resp.status_code
    except Exception:
        return method, (time.perf_counter() - started) * 1000, 0


async def worker(idx: int, base: str, headers: dict, n: int, results: list) -> None:
    async with httpx.AsyncClient(timeout=30.0) as client:
        for i in range(n):
            kind = i % 4
            if kind == 0:
                results.append(("read:status", *(await _timed(client, "GET", f"{base}/api/v1/status"))[1:]))
            elif kind == 1:
                results.append(("read:health", *(await _timed(client, "GET", f"{base}/health"))[1:]))
            elif kind == 2:
                results.append(("read:runs", *(await _timed(client, "GET", f"{base}/api/v1/runs?limit=5", headers=headers))[1:]))
            else:
                results.append(("write", *(await _timed(
                    client, "POST", f"{base}/api/v1/runs", headers=headers,
                    json={"query": "https://en.wikipedia.org/wiki/Jawan_(2023_film)"},
                ))[1:]))


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8011")
    parser.add_argument("--concurrency", type=int, default=50)
    parser.add_argument("--requests-per-client", type=int, default=20)
    parser.add_argument("--api-key", default="dev-key")
    args = parser.parse_args()

    headers = {"x-api-key": args.api_key}
    # Warmup (untimed): prime caches/pools/JIT-free paths per worker process,
    # standard load-test practice; the first-hit costs are reported in the
    # report narrative, not hidden silently.
    async with httpx.AsyncClient(timeout=30.0) as warm:
        for path in ("/health", "/api/v1/status", "/api/v1/runs?limit=5"):
            for _ in range(3):
                await warm.get(f"{args.base}{path}", headers=headers)
    results: list = []
    started = time.perf_counter()
    await asyncio.gather(*[
        worker(i, args.base, headers, args.requests_per_client, results)
        for i in range(args.concurrency)
    ])
    elapsed = time.perf_counter() - started

    report = {"concurrency": args.concurrency, "requests_per_client": args.requests_per_client,
              "total_requests": len(results), "elapsed_seconds": round(elapsed, 2)}
    labels = sorted({k for k, _, _ in results})
    for label in labels:
        slo = 500.0 if label == "write" else 300.0
        lat = [ms for kind, ms, _ in results if kind == label]
        codes = {}
        for kind, _, code in results:
            if kind == label:
                codes[code] = codes.get(code, 0) + 1
        report[label] = {
            "count": len(lat),
            "p50_ms": round(percentile(lat, 50), 1),
            "p95_ms": round(percentile(lat, 95), 1),
            "p99_ms": round(percentile(lat, 99), 1),
            "max_ms": round(max(lat), 1) if lat else 0.0,
            "slo_p95_ms": slo,
            "slo_meets": percentile(lat, 95) < slo,
            "status_codes": codes,
        }
    print(json.dumps(report, indent=2))
    read_lat = [ms for k, ms, _ in results if k.startswith("read")]
    report["read"] = {"count": len(read_lat), "p95_ms": round(percentile(read_lat, 95), 1),
                      "slo_p95_ms": 300.0, "slo_meets": percentile(read_lat, 95) < 300.0}
    return 0 if (report["read"]["slo_meets"] and report.get("write", {}).get("slo_meets")) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
