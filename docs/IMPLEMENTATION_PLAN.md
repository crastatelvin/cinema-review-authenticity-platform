# Cineverity — Full Technical Implementation Plan

| Field | Value |
|---|---|
| Document | `docs/IMPLEMENTATION_PLAN.md` |
| Version | 1.2 |
| Date | 2026-12-07 |
| Status | Execution plan — master checklist (post gap-audit) |
| Related | `docs/UPGRADE_PLAN.md` (strategy, architecture, research) |
| Repo | `crastatelvin/cinema-review-authenticity-platform` |
| Product | **Cineverity — Review Authenticity Intelligence** |

---

## 0. How to use this document

This is the build document. `UPGRADE_PLAN.md` explains **why**; this file specifies **what**, **where**, and **in what order**, with a checkbox per unit of work.

**Conventions**

- Task IDs: `P<phase>-<nn>` (e.g. `P1-07`). Reference them in commits and PRs.
- Estimates assume one developer with AI pair-programming, focused days.
- Every task has an acceptance criterion. A task is done only when the criterion is demonstrably met.
- `[x]` = verified done · `[ ]` = not started · `[~]` = in progress.
- "Verified" means executed and observed, not "looks correct".
- Every task carries an explicit `Accept:` clause. The verifier (`scripts/verify_plan.py`) fails if a task lacks one.

**Definition of done (applies to every task)**

1. Code merged to `main` with the task ID in the commit subject.
2. The acceptance check has been executed and its output pasted into the PR description.
3. Tests added or updated, and green in CI.
4. Database change: forward and backward migration both run clean.
5. Docs updated in the same PR (plan checkbox, methodology if behaviour changed).
6. Observability: at least one log line or metric covering the new path, keyed by `run_id` where relevant.
7. No new secret in the repo, the bundle, or an image layer.

**Marking conventions**

- A task may only be checked `[x]` by the person who ran its acceptance check.
- If a task is cut, it is struck through with a one-line reason — not silently deleted.
- New scope is added as a new task ID at the end of its phase; IDs are never reused.

**Phase map**

| Phase | Theme | Duration | Exit gate |
|---|---|---|---|
| P0 | Stabilize the running system | 3–5 days | Fresh clone boots green, CI catches boot failures and plan drift |
| P1 | India-first analysis core | 3–4 weeks | Title or URL → per-review risk with evidence, persisted and exposed |
| P2 | Engine credibility | 3–4 weeks | Calibrated models, published metrics, drift monitoring, replay |
| P3 | Product & research depth | 4–5 weeks | Auth, billing, compare, monitors, exports, corrections, datasets, public reports |
| P4 | Hardening & launch | 2–3 weeks | Public beta inside SLOs |

---

## 1. Product definition and primary flow

### 1.1 One-sentence definition

Cineverity answers: **"Is the review activity around this film organic, or is it being coordinated?"** — for Indian and global releases, with per-review evidence, coverage disclosure, and reproducible runs.

### 1.2 Primary flow (the user's idea, made precise)

```text
User enters a movie name OR a review-page URL
        │
        ▼
[1] Resolve        Title → canonical film (TMDB/IMDb ID, year, language, release date)
        │          URL   → detect platform + extract title, then resolve
        ▼
[2] Confirm        If ambiguous, user picks from 3–5 candidates (poster, year, language)
        │
        ▼
[3] Plan sources   Based on language, release date, and platform availability
        │
        ▼
[4] Collect        Isolated per-source fetches, timeouts, coverage recorded
        │
        ▼
[5] Normalize      Language/script, rating scale, timestamps, author, verified flag
        │
        ▼
[6] Dedupe/cluster Exact + near-duplicate clusters (MinHash + embeddings)
        │
        ▼
[7] Score          Per-review signals → per-review risk → per-platform → overall
        │
        ▼
[8] Explain        Top reasons, evidence spans, timeline, coverage, confidence
        │
        ▼
[9] Persist        Every number traceable to stored reviews and signals
```

### 1.3 Prior art and why this is different

Review-authenticity tools exist; none of them do this job for Indian cinema.

| Prior art | What it does | Why it is not this product |
|---|---|---|
| Fakespot / ReviewMeta | Grades product listings on Amazon/Walmart from review patterns | E-commerce, English-first, no film release-window model, no per-review evidence API |
| Yelp / Google spam classifiers | Internal trust-and-safety scoring | Not published, not auditable, single-platform, tied to one company's data |
| Academic deceptive-review research (OpSpam, YelpCHI) | Classifiers on restaurant/hotel corpora | English-only, no code-mixed text, no temporal/coordination layer, no product |
| Box-office trackers (Sacnilk, Box Office India) | Reports collections | Treat review sentiment as an input, never test whether it was manufactured |
| Brand-safety / social-listening suites | Aggregate sentiment dashboards | No authenticity model, no per-review risk, no coverage discipline |

The differentiator is not "a better classifier". It is the combination of **India-specific signals** (release-window coordination, Hinglish/Indic code-mixing, staggered regional release) + **per-review evidence** + **declared coverage**. That combination does not exist as a product today.

### 1.4 Success criteria

A plan without target numbers cannot fail, which means it cannot be managed. These are the numbers that decide whether the product works.

| Dimension | Metric | Target at public beta | How measured |
|---|---|---|---|
| Answer quality | Per-review precision at the "high" band | ≥ 0.85 on the annotated golden set | Held-out evaluation, per language |
| Answer quality | Recall at "high" band | ≥ 0.60 | Same |
| Calibration | Expected calibration error | ≤ 0.08 | Reliability curve |
| Trust | Share of runs with ≥ 2 independent sources | ≥ 90 % | `run_stages` |
| Trust | Share of displayed scores with coverage ≥ 70 % | 100 % (enforced) | API assertion |
| Speed | p95 time to first platform result | < 15 s | OTel trace |
| Speed | p95 full run (≤ 2,000 reviews) | < 5 min | OTel trace |
| Reliability | Run completion rate (not counting user cancel) | ≥ 99 % | `runs.status` |
| Coverage | Median sources successfully collected per India run | ≥ 4 | `run_stages` |
| Adoption | Share of new users who complete a run | ≥ 60 % | Product analytics |
| Reproducibility | Share of published reports re-derivable from the manifest | 100 % | Quarterly audit |
| Cost | Blended cost per 2,000-review run | ≤ US$0.40 | `usage_events` |

Until the golden set exists (P2-01/P2-11), these are targets, not measurements. They are recorded here so P2 cannot quietly redefine success.

### 1.5 Deliberately out of scope (v1)

Stating exclusions prevents scope drift and stops reviewers asking for them.

| Excluded | Reason | Revisit |
|---|---|---|
| Defeating bot challenges or CAPTCHAs | Legal and reproducibility risk (§7.5) | Only with written permission, per domain |
| Naming individual reviewers as fake | Defamation and privacy exposure | Never — aggregate only |
| Box-office prediction | Different product, different data | v3 at the earliest |
| Real-time streaming ingestion (sub-second) | Cost without analytic benefit; release windows are hours | v2 if a monitor needs it |
| Mobile apps | Web is sufficient for research users | Post-beta |
| Web series / OTT shows | Same engine, but release calendar and sources differ materially | v2 |
| Full review-text redistribution | Copyright and platform terms | Only under licence |
| Automated enforcement (reporting accounts, petitions) | We produce evidence, not verdicts | Never by default |

### 1.6 Non-negotiable semantics

1. **Per-review scoring is the product.** A movie-level number without review-level evidence is not acceptable.
2. **Coverage is displayed.** If a source is missing or a signal is unavailable, the UI says so and the score renormalizes — missing data never counts as "clean".
3. **Risk, not accusation.** Output says "elevated coordination risk", never "these reviewers are fake".
4. **Reproducibility.** Every run stores source versions, model versions, config hash, and fetched-at timestamps.
5. **One failing source never fails a run.**

---

## 2. What already exists (verified in a live run)

| Layer | Current implementation | File |
|---|---|---|
| Input | `query: str` (title or URL) | `backend/app/schemas.py` |
| Source selection | Title → TMDB, Reddit, OMDb. URL → + IMDb, RT, Metacritic, Letterboxd, BMS, Koimoi, Bollywood Hungama, TOI, generic | `backend/app/services/analysis_service.py:68-100` |
| Collection | Async httpx, 25 s timeout, robots check, generic paragraph extraction, 100–120 blocks | `backend/app/scrapers/*` |
| Normalization | Whitespace collapse; langdetect; rating/timestamp only when the source provides them | `backend/app/scrapers/base.py` |
| "Fake" signal | `martin-ha/toxic-comment-model` (toxicity, not deception) | `backend/app/ml/fake_detector.py` |
| Duplication | Exact normalized-text match | `backend/app/ml/duplicate.py` |
| Templates | First-6-word frequency | `backend/app/ml/heuristics.py:12-17` |
| Burstiness | Share of gaps < 30 min (needs timestamps) | `backend/app/ml/heuristics.py:20-26` |
| Rating mismatch | 10-word English lexicon vs `(rating-5)/5` | `backend/app/ml/sentiment.py` |
| Language | langdetect + 4-token fallback; ×1.05 multiplier for hi/hinglish | `backend/app/ml/multilingual.py` |
| Aggregation | Fixed weights `[.45,.2,.15,.1,.1]`, `1-sigmoid(4x-1.2)`, platform mean − 10×divergence | `backend/app/ml/aggregator.py` |
| Verdict | ≥75 mostly genuine, ≥50 mixed, else high risk | `backend/app/agents/report_composer.py` |
| Persistence | Movie(title=query), Review, 384-d embedding, PlatformReport | `backend/app/db/models.py` |
| API | `POST /api/analyze`, `GET /api/analyze/{id}`, `POST /api/chat` (SSE), `/health`, `/metrics` | `backend/app/api/routes/*` |
| UI | Input, polling job page, score card, platform bars, chart, placeholder flagged list, template chat | `frontend/app/*`, `frontend/components/*` |
| Running proof | 76 Wikipedia reviews → score 76.81; 6 tables; SSE chat works | Live Kiri/Compose run |

### 2.1 Defects that directly affect the idea

| # | Defect | Effect on the India use case |
|---|---|---|
| D1 | `selectolax.parser.HTMLParser` import fails on selectolax ≥ 1.0 | Fresh installs crash; scrapers unusable |
| D2 | Title search never queries Indian platforms | "Search Jawan" produces TMDB/Reddit/OMDb only — the Indian corpus is unreachable for the primary flow |
| D3 | Token-level language detection fails on Hinglish | Hindi/Roman-Hindi reviews mislabelled, then scored by an English toxicity model |
| D4 | Toxicity ≠ deception | Score is not measuring review manipulation |
| D5 | Scraped sources set no `posted_at`/`rating` | Burstiness and mismatch are structurally 0 — 25 % of the weight is dead |
| D6 | Missing signals are treated as 0 | Real risk is diluted whenever data is absent |
| D7 | OMDb aggregates become pseudo-reviews | Fictional text enters the corpus and is scored |
| D8 | One failing source fails the job | An Indian site blocking the crawler kills the entire analysis |
| D9 | No per-review API or storage of signals | Cannot deliver the product's core output |
| D10 | Divergence subtracted from the score | Cross-platform divergence is evidence of coordination, not a quality penalty |

---

## 3. Gap analysis: idea vs. current logic

| Requirement implied by the idea | Today | Required change |
|---|---|---|
| Accept name **or** URL and search | Accepts both, but name path is source-poor | Title resolution + source planner (P1-02, P1-03) |
| Indian review sources | BMS/Koimoi/BH/TOI exist only on the URL path; JS-heavy pages parse to nothing | Platform adapters + API-first access + fixtures (P1-08…P1-12) |
| Understand Hinglish/code-mixed text | langdetect only; English lexicon and model | Script-aware language ID + multilingual models (P2-03) |
| Detect Indian fake-review patterns | None of them | Indian signal pack S3/S4/S9/S10/S11 (P1-16…P1-20) |
| Score **each review** | Only a movie-level blob | Persist per-review signals and expose them (P1-14, P1-22) |
| Explain why | One-sentence template | Reasons + evidence spans + waterfall (P1-23, P3-04) |
| Handle a blocked source gracefully | Whole job fails | Isolation + coverage (P1-06) |
| Compare platforms | Averaged with a penalty | Divergence as signal + comparison view (P2-09, P3-03) |
| Trust the number | No CI, no calibration, missing data ignored | Coverage-aware aggregation + CI + calibration (P2-08) |

### 3.1 The five gaps, decomposed

The defects above are often described as "the scraper doesn't work." They are three different classes of problem and need three different fixes. Conflating them is how projects buy a browser when they needed a data model.

| Gap | Class | CloakBrowser fixes it? | Actual fix |
|---|---|---|---|
| "Jawan" never reaches Indian sources | **Control flow** | No | Title resolver + source planner (P1-02, P1-03) |
| BMS returns zero reviews | **Render + access** | Partly (render), no (access rights) | JSON payload discovery, Playwright renderer, partner access (P1-28, P1-32) |
| Hinglish mislabelled, English toxicity model | **NLP** | No | Script-aware language ID + multilingual models (P2-03) |
| Only a movie-level score | **Data model + API** | No | `review_signals`, per-review risk, explorer endpoints (P1-14, P1-22) |
| Missing timestamps/ratings count as 0 | **Math** | No | Coverage-aware renormalisation (P1-15, P1-21) |

**Design consequence:** a browser is a *transport* choice, not an analysis feature. It belongs behind the collector interface (§7.5) and must never be load-bearing for scoring, storage, or explanation.

**Measured access reality (2026-12-07, plain HTTP with a real desktop UA):**

| URL | Result | Body |
|---|---|---|
| `in.bookmyshow.com/movies/...` | 403 | Cloudflare "Just a moment…" |
| `imdb.com/title/.../reviews/` | 202, 0 bytes | bot wall |
| `koimoi.com/reviews/...` | 403 | Cloudflare challenge |

This is why the current collector cannot see these pages: it is not a selector problem, it is no-response. §7.5 specifies the renderer tier for the permitted cases; §7.6 specifies the access track for the rest.

---

## 4. Target architecture

```text
Next.js 15 (App Router, TS)
  /  /app  /app/new  /app/runs/[id]  /app/compare  /app/monitors
  /app/datasets  /app/benchmark  /methodology  /r/[token]
  Tailwind + shadcn/ui · TanStack Query · SSE · glass-accent chrome
        │ HTTPS
Caddy (TLS, rate limit, security headers)
        │
FastAPI (async, Pydantic v2)
  OIDC auth · orgs · RBAC · scoped keys · quotas · audit
  REST /api/v1 · SSE /runs/{id}/events · webhooks
        │
Postgres 16 + pgvector      Redis 7 (streams, cache, locks)      S3/MinIO
        │
Celery workers — stage-isolated, idempotent, retryable
  resolve → plan → fetch(source×N) → normalize → dedupe → cluster
  → score → calibrate → aggregate → explain → persist
        │
Source adapters (API-first) ── AI Gateway (LiteLLM or in-house)
        │
OTel · Sentry · Prometheus · Grafana · structlog
```

### 4.1 Repository target layout

```text
apps/web/            Next.js
apps/api/            FastAPI
packages/engine/     signals, scoring, calibration (pure, testable)
packages/collectors/ adapters + compliance registry
packages/shared/     generated types, design tokens
ml/training/         fine-tuning + evaluation
ml/benchmarks/       public benchmark definitions
docs/                methodology, ADRs, plans
infra/               compose, terraform/k8s
```

Interim: keep the current `backend/`/`frontend/` split and introduce `backend/app/engine/` as the pure package, so the migration is incremental.

---

## 5. Data model v2

### 5.1 New/changed tables

| Table | Purpose | Key columns |
|---|---|---|
| `titles` | Canonical film | `id, tmdb_id, imdb_id, name, original_name, year, original_language, countries[], runtime, metadata jsonb` |
| `title_releases` | Release events, one row per market/format | `id, title_id, region, language, kind (theatrical\|ott\|re_release), release_date, confidence, source` |
| `runs` | One analysis invocation | `id, project_id, title_id, input_type, input_value, status, seed, config_hash, code_version, model_version_id, timezone, started_at, finished_at, stats jsonb` |
| `run_stages` | Progress | `id, run_id, stage, source_key, status, started_at, finished_at, counts jsonb, error` |
| `run_events` | Replayable events | `id bigserial, run_id, seq, type, payload jsonb, created_at` |
| `sources` | Registry + compliance | `id, key, name, kind, license_status, robots_policy, tos_url, rate_limit, allowed_paths, enabled` |
| `reviews` | Normalized review | `id, run_id, source_id, external_id, platform, identity_key, author_hash, author_display, language, script, rating, rating_scale, verified, city, text, posted_at, timestamp_precision, fetched_at, source_url, raw_hash, content_hash, is_deleted, first_seen_at, last_seen_at, cluster_id, release_relative_hours, release_basis` |
| `review_embeddings` | Vector per review | `review_id, model, dim, vector, created_at` |
| `review_signals` | Per-signal values | `review_id, signal, value, confidence, available, evidence jsonb, model_version` |
| `review_flags` | Reasons | `review_id, code, severity, weight, evidence jsonb` |
| `clusters` | Near-duplicate groups | `id, run_id, method, size, cohesion, representative_review_id, meta` |
| `baselines` | Cohort priors for S4/S6/S9 | `id, dimension, cohort_key, metric, value, n, source, version, computed_at` |
| `platform_reports` | Platform result | `run_id, platform, risk_index, ci_low, ci_high, review_count, coverage jsonb, breakdown jsonb, status` |
| `run_scores` | Immutable score versions | `id, run_id, model_version_id, weights_version, risk_overall, ci_low, ci_high, computed_at, is_current` |
| `reports` | Shareable output | `id, run_id, token, visibility, version, changelog jsonb, expires_at, snapshot jsonb` |
| `corrections` | Appeals and right of reply | `id, run_id, report_id, requester_type, requester_contact, claim, status, decision, decided_at, notes` |
| `datasets` / `dataset_items` | Research snapshots | versioned, Parquet export, DOI metadata |
| `annotations` | Ground truth | `review_id, annotator_id, label, confidence, notes, guideline_version` |
| `model_versions` | Registry | `name, task, artifact_uri, metrics jsonb, card_md, approved_by, approved_at` |
| `webhook_endpoints` / `webhook_deliveries` | Outbound events | `id, org_id, url, secret_hash, events[], active` / `id, endpoint_id, event, payload, attempts, status, next_retry_at` |
| `api_idempotency` | Replay-safe writes | `org_id, key, request_hash, response jsonb, status, created_at, expires_at` |
| `usage_events`, `audit_log` | Metering/compliance | as in `UPGRADE_PLAN.md` §4 |

### 5.2 Critical constraints

- `UNIQUE (run_id, source_id, external_id)`
- `UNIQUE (org_id, key)` on `api_idempotency`, with a 24-hour TTL sweep
- `UNIQUE (platform, identity_key)` for cross-run review identity (edit/deletion detection)
- `CHECK (risk_index BETWEEN 0 AND 100)`
- `CHECK (rating BETWEEN 0 AND 10)` after normalization
- `CHECK (timestamp_precision IN ('exact','hour','day','approximate'))`
- HNSW index on `review_embeddings.vector` (cosine), `WHERE model = :active_model`
- `run_events` partitioned by month at volume
- Only one `run_scores.is_current = true` per run (partial unique index)
- All timestamps `timestamptz`, stored UTC; no naive datetimes anywhere
- Row-level security on every tenant-scoped table (`org_id = current_setting('app.org_id')::uuid`), not only repository-layer filtering

### 5.3 Reproducibility manifest (stored per run)

```json
{
  "run_id": 42,
  "code_version": "git:abc1234",
  "model_versions": {"deception": "v0.3.0", "sentiment": "muril-v1", "embeddings": "paraphrase-multilingual-MiniLM-L12-v2"},
  "config_hash": "sha256:…",
  "seed": 42,
  "timezone": "Asia/Kolkata",
  "weights_version": "w-2026-12-01",
  "sources": [{"key": "tmdb", "policy": "api"}, {"key": "reddit", "policy": "api"}],
  "coverage": {"requested": 8, "succeeded": 5, "failed": 1, "skipped": 2}
}
```

### 5.4 Review identity, edits and deletions

A review is not immutable. Monitors (§P3-06) and datasets are worthless if a changed or removed review is silently re-ingested as new.

- **Identity:** `identity_key = sha256(platform || source_id || external_id)` (or the platform's own review ID when available). Stable across runs and model versions.
- **Content hash:** `content_hash = sha256(normalized_text || rating || posted_at)`. A new hash for the same identity means the review was edited.
- **Lifecycle:** `first_seen_at`, `last_seen_at`, `is_deleted`. A review absent from a later run for the same title is marked `is_deleted`, not removed — deletion itself is a signal for S7/S12.
- **Aggregation uses the latest observed version**, and `run_scores` records which snapshot it scored.
- **Never mutate history:** a corrected review creates a new version row; the run that scored the old version still reproduces.

### 5.5 Naming reconciliation with the current schema

The live database today has `movies`, `reviews`, `review_embeddings`, `analysis_jobs`, `platform_reports`, plus Alembic's version table. Migration `0002` renames rather than duplicates:

| Today | v2 | Action |
|---|---|---|
| `movies` | `titles` (+ `title_releases`) | Rename; split release data out |
| `analysis_jobs` | `runs` (+ `run_stages`, `run_events`, `run_scores`) | Rename; keep `id` values |
| `review_embeddings` | `review_embeddings` | Keep name (earlier drafts said `embeddings`; the code is authoritative) |
| `platform_reports` | `platform_reports` | Extend with CI and coverage |

Earlier revisions of this plan referred to an `embeddings` table. It does not exist and never did; the implemented name is `review_embeddings`. Recorded here so the migration does not chase a phantom.

---

## 6. API contract v1

### 6.1 Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/titles/resolve` | Candidate list for a name/URL |
| POST | `/api/v1/runs` | Create run (`Idempotency-Key`) |
| GET | `/api/v1/runs/{id}` | Status + summary + stage states + coverage |
| GET | `/api/v1/runs/{id}/events` | SSE progress, resumable |
| POST | `/api/v1/runs/{id}/cancel` | Cancel |
| GET | `/api/v1/runs/{id}/reviews` | Paginated explorer (`platform`, `min_risk`, `lang`, `q`, `signal`) |
| GET | `/api/v1/runs/{id}/reviews/{rid}` | Signals + evidence |
| GET | `/api/v1/runs/{id}/export` | CSV / Parquet / PDF |
| POST | `/api/v1/comparisons` | Multi-run diff |
| CRUD | `/api/v1/monitors` | Scheduled runs + alerts |
| POST | `/api/v1/chat/stream` | Assistant with tools |
| CRUD | `/api/v1/datasets` | Research snapshots |
| GET | `/api/v1/benchmarks` | Public benchmark |

### 6.2 Resolve example

```http
POST /api/v1/titles/resolve
{"input": "animal"}
```

```json
{
  "input_type": "name",
  "candidates": [
    {"title_id": "tt13751694", "tmdb_id": 858485, "name": "Animal", "year": 2023,
     "language": "hi", "release_date": "2023-12-01", "poster": "…", "confidence": 0.97},
    {"title_id": "tt…", "name": "Animal", "year": 2014, "language": "en", "confidence": 0.41}
  ]
}
```

### 6.3 Run creation

```http
POST /api/v1/runs
Idempotency-Key: 5f0c…
{"title_id": "tt13751694", "mode": "india", "sources": ["tmdb","reddit","youtube","imdb"],
 "options": {"include_user_url": null, "max_reviews": 2000}}
```

```json
{"run_id": "run_01H…", "status": "queued", "estimated_seconds": 45}
```

### 6.4 Review list item

```json
{
  "review_id": "rev_01H…",
  "platform": "bookmyshow",
  "language": "hinglish",
  "rating": 10,
  "verified": false,
  "posted_at": "2023-12-01T04:12:00Z",
  "release_relative_hours": 7.2,
  "risk": 87,
  "band": "high",
  "reasons": [
    {"code": "template_phrase", "label": "PR template reuse", "weight": 0.31,
     "evidence": "blockbuster of the year"},
    {"code": "rating_text_mismatch", "label": "10/10 with negative text", "weight": 0.24,
     "evidence": "bakwas film, complete waste"}
  ]
}
```

### 6.5 API conventions

These are contract decisions, not implementation details. Deciding them late means rewriting every client.

**Errors — RFC 9457 `application/problem+json`**

```json
{
  "type": "https://cineverity.app/errors/insufficient-coverage",
  "title": "Insufficient coverage",
  "status": 422,
  "detail": "Only 1 of 5 requested sources returned reviews (min 2).",
  "instance": "/api/v1/runs/run_01H",
  "code": "INSUFFICIENT_COVERAGE",
  "retryable": false,
  "request_id": "req_01H"
}
```

Rules: stable machine `code`, human `detail`, `retryable` boolean, `request_id` echoed in `X-Request-Id`. No stack traces, no internal paths, no upstream response bodies.

**Pagination — cursor, never offset**

```http
GET /api/v1/runs/{id}/reviews?limit=50&cursor=eyJpZCI6IjEyMyJ9
```

```json
{"items": [], "next_cursor": "eyJpZCI6IjEyNCJ9", "has_more": true, "total_estimate": 1180}
```

Cursors are opaque, signed, and encode the sort key (`risk desc, id asc`). `limit` max 200. `total_estimate` may be approximate and is labelled as such.

**Filtering** — repeated params (`platform=imdb&platform=bookmyshow`), `min_risk`, `max_risk`, `band`, `language`, `verified`, `signal`, `posted_after`, `posted_before`, `q` (Postgres FTS over normalized text). Unknown params are rejected with `400`, not ignored.

**Idempotency** — `Idempotency-Key` on all `POST`. Stored 24 h keyed by `(org_id, key)`. Same key + same body hash returns the original response with `Idempotent-Replay: true`. Same key + different body returns `409 IDEMPOTENCY_KEY_REUSED`.

**Caching** — `ETag` on every `GET` collection and detail; `If-None-Match` returns `304`. `Cache-Control: private, max-age=0, must-revalidate` for run data (it changes); `public, max-age=300` for `/benchmarks` and `/methodology`.

**Rate limits** — `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`; `429` carries `Retry-After` seconds. Limits are per org per endpoint class, and the class is returned in the body.

**Versioning** — `/api/v1` is frozen at GA. Additive changes only. Removal requires a deprecation notice with `Sunset` and `Deprecation` headers and a 90-day window.

**Webhooks** — `POST` to the registered URL with `X-Cineverity-Signature: t=<unix>,v1=<hmac_sha256(secret, t + "." + body)>`. Retries: 5 attempts, exponential 1 m → 16 h, jittered. After 5, the delivery is `failed` and replayable via `POST /api/v1/webhooks/{id}/replay`. Receivers must verify the timestamp (5-minute skew) and be idempotent on `X-Cineverity-Delivery`.

**Cancellation** — `POST /runs/{id}/cancel` returns `202` and sets `cancel_requested`. Stages check the flag between units of work; the run terminates as `cancelled` with partial results retained and clearly labelled.

---

## 7. Collection layer

### 7.1 Source matrix (India-first)

| Source | Access | Reviews | Timestamps | Ratings | Verified | Priority |
|---|---|---|---|---|---|---|
| TMDB | Official API | Yes (limited) | Yes | No | No | P1 |
| Reddit | Official API | Yes | Yes | No | No | P1 |
| YouTube Data | Official API | Yes (comments) | Yes | No | No | P1 |
| IMDb | Datasets + research corpus; ToS bars scraping | 50k corpus / licence | Partial | Yes | No | P1 |
| BookMyShow | Public API/partner; site is bot-protected | Yes | Relative | Yes | Sometimes | P1 (partner) |
| Times of India | Public pages, robots-dependent | Yes | Yes | Yes | No | P2 |
| Koimoi | Public pages | Yes | Yes | Yes | No | P2 |
| Bollywood Hungama | Public pages | Yes | Partial | Yes | No | P2 |
| Desimartini / Filmfare / Pinkvilla | Public pages | Yes | Partial | Yes | No | P2 |
| Letterboxd | ToS-restricted | Yes | Yes | Yes | No | P3 (partner) |
| Rotten Tomatoes | Historical corpus / licence | Historical | Partial | Yes | No | P2 |
| Metacritic | Exclude | — | — | — | — | — |
| Douban | Exclude | — | — | — | — | — |
| X/Twitter | Paid API | Yes | Yes | No | No | P3 |

### 7.2 Compliance registry

Every source row carries `license_status`, `robots_policy`, `tos_url`, `rate_limit`, `allowed_paths`, `reviewed_by`, `reviewed_at`. A source with no compliance record cannot be enabled. User-supplied URLs are single-page, consent-based, robots-aware, never expanded into a crawl.

### 7.3 Collector behaviour

- Per-domain token bucket + global semaphore.
- `ETag`/`If-Modified-Since`; gzip/brotli; explicit timeouts.
- Jittered retries; honour `Retry-After`; circuit breaker on 403/429.
- Identifiable UA with product + contact URL; `/bot` page.
- Parse order: JSON-LD (`schema.org/Review`) → semantic HTML → versioned selectors with fixture tests.
- Store `raw_hash`, `fetched_at`, final URL, HTTP status, parser version.
- Metrics: yield, block rate, freshness, coverage %.
- Hard limits: no IP rotation to defeat blocks, no CAPTCHA solving, no fingerprint spoofing, no authenticated scraping.

### 7.4 Source planning rules

```python
if input_type == "name":
    sources = ["tmdb", "reddit", "youtube"]
    if title.original_language in {"hi", "ta", "te", "ml", "kn", "bn", "mr", "pa"}:
        sources += ["imdb", "bookmyshow", "times_of_india", "koimoi"]
elif input_type == "url":
    sources = [adapter_for_domain(url)]
    sources += ["tmdb", "reddit", "youtube"]
```

---

### 7.5 JS-rendered sources and the browser tier

Measured on 2026-12-07 with a plain HTTP client (real desktop UA, redirects enabled):

| URL | Result | Body |
|---|---|---|
| `in.bookmyshow.com/movies/...` | **403** | Cloudflare "Just a moment…" challenge |
| `imdb.com/title/.../reviews/` | **202**, 0 bytes | bot wall |
| `koimoi.com/reviews/...` | **403** | Cloudflare challenge |

So the current HTTP-only collector cannot see these pages at all. Two separate problems hide behind that fact:

1. **Rendering** — the page needs JavaScript, or is behind an interstitial that a real browser resolves. A headless browser fixes this.
2. **Access** — the site has chosen to block automated clients. A browser may still be challenged; defeating that challenge programmatically is a different act with a different risk profile (see `UPGRADE_PLAN.md` §8.5).

**Architecture:** a separate `renderer` service with a pluggable backend.

```text
Collector ──► BrowserBackend (interface)
                 ├── http        default; httpx, cheap, 95 % of volume
                 ├── playwright  JS execution, real UA, no fingerprint spoofing
                 └── <vendor>    optional; per-domain allowlist, disabled by default
```

Rules for the renderer:

- Render only pages the source permits (compliance registry) or that the user supplied.
- Extract embedded JSON first: `__NEXT_DATA__`, `application/ld+json`, XHR payloads — far more reliable than DOM scraping.
- Store the rendered HTML snapshot hash + parser version with every row.
- Per-domain concurrency 1–2, real crawl delay, no parallel pagination.
- No CAPTCHA solving, no IP rotation, no fingerprint spoofing in the default backends.
- Any optional vendor backend requires a recorded `legal_basis`, is scoped to an allowlist, runs in its own container, and logs every fetch.

**Coverage contract:** if a source cannot be fetched within policy, it is marked `blocked` or `not_authorized` and surfaced in the UI. It is never silently omitted and never replaced by a different source's numbers.

### 7.6 Access track: partnership and licensing

Everything in §7.5 still assumes the source permits automated access. For BMS, IMDb, Letterboxd and RT, the durable answer is an agreement, not a cleverer client.

**Sequence**

1. **Map the ask.** For each source: what is public, what is behind a challenge, what a partner feed would contain (complete reviews, timestamps, rating, verified flag, author pseudonym), and what the platform's own terms say.
2. **Publish credibility artifacts.** A one-page methodology, a data-protection note, and a worked example on a title where the result is uncontroversial.
3. **Ask precisely.** Complete review feed for a title; timestamps; rating; verified flag; author pseudonym; rate limits; permission to publish aggregates and short evidence snippets, not full review text.
4. **Offer something.** Methodology review, an aggregate trend report, citation, or an academic collaboration. Research programmes exist because they want the output, not the crawler.
5. **Fallback.** A licensed dataset vendor or a public research corpus for training and validation while access is pending.

**Artifacts to create**

| File | Contents |
|---|---|
| `docs/partners/access-matrix.md` | Source, what is available, ask, contact, status, terms, last contact |
| `docs/partners/methodology-onepager.md` | What is measured, what is not claimed, privacy stance |
| `docs/partners/request-email.md` | Short request template per source |
| `docs/partners/data-terms.md` | Retention, pseudonymisation, publication rules |

**Rules**

- No scraping behind an authenticated session; no evasion to "prove value" before asking.
- Every outcome is recorded; `blocked` is a coverage state, not a failure.
- Legal review of terms before a source is enabled.
- Outreach starts in week 1 of P1; do not block the build on replies.

## 8. Normalization layer

| Step | Rule |
|---|---|
| Text | HTML strip, Unicode NFC, collapse whitespace, preserve emoji for signal |
| Script | Per-token script detection (Latin / Devanagari / Tamil / Telugu / Bengali / Arabic) |
| Language | fastText `lid.176` + Hinglish heuristics; label `en`, `hi`, `hinglish`, `ta`, `te`, `ml`, `bn`, `mr`, `mixed` |
| Rating | Normalize to 0–10 using per-source scale; store `rating_scale` |
| Timestamps | ISO parse; relative ("2 days ago") → approximate from `fetched_at`, flagged `approximate=true` |
| Author | Hash with salt (`author_hash`); display name only if the source publishes it and policy allows |
| Verified | Boolean where the platform exposes a ticket/purchase badge |
| Release-relative | `release_relative_hours = (posted_at - release_date)/3600` |
| Dedupe | Exact hash first; near-dup in §9 S2 |

### 8.1 Time, calendars and the Indian release model

This is the most under-specified part of the original engine, and it silently breaks S4 if handled naively.

**Storage rules**

- All instants are `timestamptz`, stored in UTC. Naive datetimes are a bug (the current code uses `DateTime` + `datetime.utcnow()`).
- `runs.timezone` records the analysis timezone; default `Asia/Kolkata`.
- Display converts to the viewer's timezone; analysis windows do not.

**A film does not have one release date in India**

| Event | Example | Effect on signals |
|---|---|---|
| Theatrical, language version 1 | Hindi, 2023-12-01 | Primary window |
| Theatrical, other language versions | Tamil/Telugu dubbed, days later | Secondary windows |
| Regional/staggered rollout | Tier-2/3 cities, following week | Review waves at different times |
| Overseas release | Gulf/US, often 1 day earlier | Pre-release reviews that are legitimate |
| OTT release | 45–90 days later | A second, unrelated review wave |
| Re-release | Anniversary/festival | Another wave |

Consequences:

1. `title_releases` holds one row per `(region, language, kind)`; `titles` keeps no single `release_date`.
2. `release_basis` records which release a review was measured against, and `release_relative_hours` is computed against **the earliest release in the platform's market**, not the global minimum.
3. A review posted before the *overseas* release is not "pre-release fraud"; it is early. Pre-release signalling only fires when the review precedes **every** release for that market.
4. OTT and re-release waves are segmented out of S4, otherwise a legitimate second wave looks like a burst.
5. If only one release date is known and its confidence is low (`< 0.7`), S4 degrades to `available=0` rather than guessing.

**Timestamp precision**

Relative labels ("2 days ago", "a week ago") are buckets, not instants. Store `timestamp_precision` and never compute a burst z-score from `approximate` rows; use them only for coarse windows.

**Timezone correctness tests**

- A review at `2023-12-01T02:00Z` is `07:30 IST` — day-1, not pre-release.
- A run requested in `America/New_York` produces the same risk as one requested in `Asia/Kolkata`.
- A film with an overseas release one day early does not trip the pre-release signal.

### 8.2 Data quality gate

Every collected row passes a validator before persistence. Failures are quarantined with a reason, never silently dropped and never scored.

| Check | Rule | On failure |
|---|---|---|
| Required fields | `platform`, `text` (non-empty after strip), `source_url` | Quarantine `missing_field` |
| Text length | 3–20,000 chars | Quarantine `length` |
| Duplicate identity | `identity_key` unique per run | Merge into existing row |
| Rating range | Within the source's declared scale | Null the rating, flag `rating_out_of_range` |
| Timestamp sanity | Not more than 1 day in the future; not before 1990 | Null the timestamp, flag `timestamp_invalid` |
| Encoding | Valid UTF-8, no replacement-character ratio > 5 % | Quarantine `encoding` |
| Language | Detected label in the supported set | Label `unknown`, keep |
| Script mix | Scripts match the detected language within tolerance | Flag `script_mismatch` |
| PII | Email/phone/URL-in-text patterns | Redact, flag `pii_redacted` |

Quarantine counts appear in `run_stages.counts` and in the coverage panel. A run with a high quarantine rate is visibly degraded — not quietly smaller.

---

## 9. India-context signal engine

Twelve signals. Each returns `value ∈ [0,1]`, `confidence ∈ [0,1]`, `available ∈ {0,1}`, and evidence. **Missing signals are `available=0`, never `0.0`.**

### S1 — Deceptive-review probability

- **What:** calibrated probability that a review is non-organic/deceptive.
- **Model:** fine-tuned DistilBERT/DeBERTa (EN) + MuRIL/IndicBERT (HI/mixed); ONNX CPU inference.
- **Inputs:** text, language, rating, length, emoji ratio.
- **Training data:** Deceptive Opinion Spam, YelpCHI, Amazon Reviews, plus annotated Indian film reviews.
- **Output:** `p ∈ [0,1]`, temperature/isotonic calibrated.
- **Replaces:** `martin-ha/toxic-comment-model`.
- **Failure mode:** sarcasm and genuine hype; mitigate with calibration and high-precision thresholds.

### S2 — Near-duplicate clustering

- **What:** review belongs to a text cluster.
- **Method:** MinHash LSH (Jaccard ≥ 0.8) + embedding cosine (≥ 0.92).
- **Value:** `min(1, (cluster_size - 1) / 4) × cohesion`.
- **Evidence:** representative text + member IDs.
- **India note:** catches translated/copy-pasted PR text and the same review posted to BMS, IMDb, and TOI.

### S3 — Template / PR phrase reuse

- **What:** match against a curated Indian film-PR phrase library plus corpus n-gram rarity.
- **Value:** `max(phrase_match, inverse_ngram_frequency)`.
- **Evidence:** matched span and offset.
- **Starter library:** Appendix A.
- **India note:** templates differ by language; keep separate lexicons for English, Hinglish, and Devanagari.

### S4 — Temporal coordination

- **Pre-release share:** reviews before `release_date` (strong signal where the platform allows it).
- **Burst z-score:** 1-hour bins around release; `z = (obs − exp)/sqrt(exp)` against a baseline curve for language/genre.
- **Inter-arrival test:** KS against exponential; regular spacing suggests automation.
- **Hour-of-day entropy:** unusually low entropy (e.g. all 10:00–18:00) suggests an agency schedule.
- **Value:** logistic combination of the above; `available=0` if timestamps are absent.
- **India note:** release-window manipulation is the dominant pattern; day-1 and first-weekend windows are weighted higher.

### S5 — Rating–text consistency

- **What:** disagreement between star rating and sentiment/ABSA.
- **Sentiment:** multilingual model (MuRIL/IndicBERT) with negation and emoji handling.
- **Value:** `|r_norm − s|`, where `r_norm = 2·(rating/10) − 1` and `s ∈ [−1,1]`.
- **Flag:** `> 0.6`.
- **India note:** "10/10 — bakwas, time waste" and "1/10 — paisa vasool" are the canonical cases.

### S6 — Rating distribution anomaly

- **What:** platform-level shape.
- **Metrics:** bimodality coefficient, entropy, 5★/1★ mass, mid-range gap.
- **Baseline:** per language × genre × year cohort.
- **Value:** normalized deviation from baseline.
- **India note:** J-shaped distribution with a hollow middle is the classic brigade signature.

### S7 — Reviewer concentration

- **What:** few authors produce many reviews in a short window.
- **Metrics:** max reviews/author/hour, Herfindahl index over authors, share of first-seen authors.
- **Value:** normalized against platform baseline.
- **Privacy:** aggregate only; authors stored hashed.

### S8 — Cross-platform divergence

- **What:** one platform's risk differs sharply from the median of the others.
- **Value:** `|risk_p − median(risk_others)| / 50`, clipped to 1.
- **Logic change:** this is a **signal**, not a subtraction from the final score.
- **India note:** BMS 9.2 vs IMDb 5.4 vs Reddit negative is exactly the pattern worth surfacing.

### S9 — Language-mix anomaly

- **What:** observed language/script distribution diverges from the film's expected audience.
- **Method:** Jensen–Shannon divergence vs cohort baseline; script anomaly share.
- **India note:** sudden formal English reviews on a mass-market Hindi film, or a spike in a language with no theatrical release in that market.

### S10 — Verified-ratio anomaly

- **What:** high ratings concentrated among unverified reviewers.
- **Value:** `(1 − verified_share) × high_rating_share`, `available=0` when the platform exposes no badge.
- **India note:** BMS exposes booking context on some surfaces; treat as partial coverage.

### S11 — Brigade / competitor targeting

- **What:** reviews that praise one title while attacking a named rival, with author overlap across both.
- **Method:** NER for film/star names + sentiment polarity + reviewer-overlap graph.
- **Value:** share of reviews with rival-negative polarity, plus Jaccard of reviewer sets.
- **India note:** star-fan armies and release-date clashes; aggregate only, never name individuals.

### S12 — Coordination graph

- **What:** connected components of reviewers linked by shared rare phrases or co-bursting (< 10 min) in the same language.
- **Value:** `min(1, component_size / 20) × edge_density`.
- **Evidence:** component summary, not individual accusations.

### 9.1 Signal availability by source (expected)

| Signal | TMDB | Reddit | YouTube | IMDb | BMS | TOI/Koimoi/BH |
|---|---|---|---|---|---|---|
| S1 deception | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S2 duplicates | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S3 templates | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S4 temporal | ✓ | ✓ | ✓ | ~ | ~ | ~ |
| S5 mismatch | – | – | – | ✓ | ✓ | ✓ |
| S6 distribution | – | – | – | ✓ | ✓ | ✓ |
| S7 author | ✓ | ✓ | ✓ | ~ | ✓ | ~ |
| S8 divergence | platform-level | | | | | |
| S9 language mix | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S10 verified | – | – | – | – | ~ | – |
| S11 brigade | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S12 graph | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

`~` = partial/approximate.

---

## 10. Scoring, calibration, confidence

### 10.1 Per-review risk

```text
risk_raw(i) = Σ_j a_ij · w_j · s_ij  /  Σ_j a_ij · w_j
risk(i)     = calibrate_review(risk_raw(i)) × 100
```

- `a_ij ∈ {0,1}` availability, `w_j` versioned weight, `s_ij` signal value.
- Review-level signals: S1, S2, S3, S5, S4-individual, S7.
- Calibration: isotonic or Platt fitted on annotated data.

### 10.2 Per-platform risk

```text
risk_platform(p) = calibrate_platform( Σ_i n_i · risk(i) / Σ_i n_i , platform_signals )
```

Platform-level signals: S4, S6, S8, S9, S10, S11, S12.

### 10.3 Overall

```text
risk_overall = Σ_p q_p · risk_platform(p) / Σ_p q_p
q_p = review_count_p × source_reliability_p
```

- Divergence enters as S8, **not** as a penalty.
- If `Σ a·w < 0.5` or `n < 30`: `status = "insufficient_coverage"`, no point estimate.

### 10.4 Confidence interval

- 1,000 bootstrap resamples over reviews; report 2.5/97.5 percentiles.
- Platform-level signals bootstrapped over review subsets.
- CI width is displayed; wide CI means "not enough data".

### 10.5 Bands

| Risk | Label | UI |
|---|---|---|
| 0–24 | Low | green |
| 25–44 | Moderate | lime/amber |
| 45–64 | Elevated | amber |
| 65–100 | High | red |

Always shown with `n`, coverage, and CI. Legacy `authenticity_score` = `100 − risk` for compatibility, but risk is the primary display.

### 10.6 Weight priors (versioned, to be learned)

| Signal | Prior weight |
|---|---|
| S1 deception | 0.30 |
| S2 duplicates | 0.15 |
| S3 templates | 0.10 |
| S4 temporal | 0.15 |
| S5 mismatch | 0.10 |
| S6 distribution | 0.08 |
| S7 author | 0.07 |
| S9 language mix | 0.03 |
| S10 verified | 0.02 |
| S8/S11/S12 | platform-level modifiers |

Store as `weights_version`; change only with a benchmark run.

### 10.7 Baselines and cold start

S4, S6, S7 and S9 all compare against a cohort baseline. On day one there are no baselines, and the most common failure is to invent one. The rule: **a signal without a real baseline is `available=0`**, not a default of 0.5.

| Stage | Baseline available | Method |
|---|---|---|
| Day 0 | None | S4/S6/S9 unavailable; only per-review text signals (S1–S3, S5) contribute |
| Bootstrap (P1-36) | Global + per-language priors | Derived from the public historical corpora (IMDb 50k, TMDB historical ratings, Reddit archives); stored in `baselines` with `n` and `source` |
| Cohort (P2-07) | `language × genre × year` | Computed nightly from stored runs; hierarchical shrinkage toward the language prior |
| Mature | Per-platform, per-market | Empirical Bayes with `n`-dependent weight |

**Hierarchical shrinkage**

```text
baseline_effective = (n_cohort · baseline_cohort + κ · baseline_parent) / (n_cohort + κ)
```

`κ` is set so that a cohort with fewer than 50 reviews contributes almost nothing. Every baseline row records `version`, `n`, and `source`, and the run manifest names the baseline version used.

**Refresh and backfill**

- Nightly job recomputes cohorts from completed runs; versioned by date.
- Changing a baseline never rewrites an old run: `run_scores` keeps the version it used.
- Backfill of a new baseline is a replay (P2-19), producing new score rows.

### 10.8 Statistical validity

A number with a confidence interval is still wrong if the interval assumes independence that does not hold.

| Issue | Why it matters here | Handling |
|---|---|---|
| Clustered dependence | Reviews are correlated within an author and within a near-duplicate cluster | Cluster bootstrap: resample **authors and clusters**, not rows |
| Composition effects | Platform mixes differ; a platform with 12 reviews can swing the mean | Weight by `n`; require `n ≥ 30` before a platform point estimate |
| Multiple comparisons | Scanning many titles/platforms produces false positives | Benjamini–Hochberg FDR at 5 % when reporting a set of titles |
| Effect size vs significance | A statistically real difference can be practically tiny | Report both the difference and its CI; S8 uses a minimum effect threshold (0.15) before it contributes |
| Model uncertainty | The classifier's own error propagates into the score | Report a band, not a decimal; propagate calibration uncertainty into the bootstrap |
| Selection bias | Only sources we can access are measured | Coverage is part of the output; never present the score as population-wide |
| Temporal leakage | Training on the same title's later reviews | Split by title, not by review (P2-16) |

**Divergence test (S8):** two-proportion permutation test on "high-risk share" between platforms, 10,000 permutations, reported with the effect size. A divergence that is not significant is reported as "no material divergence", not as a finding.

**Rounding:** risk to one decimal internally, integers in the UI, and never more precision than the CI supports.

---

## 11. Real-time run orchestration

### 11.1 Stages

`resolve → plan → fetch(source×N) → normalize → dedupe → cluster → score → calibrate → aggregate → explain → persist`

### 11.2 Events

Redis Streams (`XADD run:{id}:events`), SSE endpoint with `Last-Event-ID` replay.

```text
event: stage
id: 43
data: {"stage":"fetch","source":"bookmyshow","status":"completed","count":412,"elapsed_ms":1820}

event: partial
id: 44
data: {"platform":"bookmyshow","risk":71.2,"n":412,"coverage":0.86}

event: run.completed
id: 45
data: {"risk_overall":63.4,"ci":[58.1,68.7],"n":1180,"status":"ok"}
```

- Heartbeat every 15 s; terminal event closes the stream.
- UI shows partial platform cards as they complete.

### 11.3 Isolation contract

- Each source: own timeout, retry budget, circuit breaker.
- A failed source records `status=failed`, `error`, `coverage=0` — never aborts the run.
- `asyncio.gather(..., return_exceptions=True)` and explicit per-task handling.

### 11.4 Job semantics

"Celery" is not a design. These are the properties the queue must have.

| Property | Decision |
|---|---|
| Task identity | `(run_id, stage, source_key)` — re-running the same unit is a no-op |
| Acknowledgement | `acks_late=True`, `reject_on_worker_lost=True`; visibility timeout longer than the slowest stage |
| Transient failures | Timeout, `5xx`, `429`, connection error → retry 3× with exponential backoff + jitter |
| Permanent failures | `4xx`, robots disallow, compliance disabled → no retry, record and continue |
| Poison messages | After max retries → dead-letter queue; run marked `partial`, never stuck |
| Duplicate delivery | Idempotent by task identity + row-level upsert on `(run_id, source_id, external_id)` |
| Cancellation | `runs.cancel_requested` checked between stages and every N pages; partial results retained and labelled |
| Priorities | Interactive runs > scheduled monitors > dataset backfill > re-embedding |
| Backpressure | Per-org concurrent-run cap (default 3) and global queue-depth alarm; `429` at the API when exceeded |
| Long stages | Chunked by page; each chunk is its own task so a retry does not refetch everything |
| Stuck detection | Stage heartbeat to Redis; no beat for 2× timeout → mark failed, release the run |
| Ordering | Per-run stages are sequential; sources within a stage are parallel |

**Failure taxonomy recorded on `run_stages.status`:** `ok`, `partial`, `blocked`, `not_authorized`, `rate_limited`, `error`, `cancelled`, `skipped`. Every value is renderable in the coverage UI.

---

## 12. AI layer

### 12.1 Gateway

One interface (`stream`, `embed`, tools) over LiteLLM Proxy or in-house adapters: OpenAI, Azure, Anthropic, Gemini/Vertex, Mistral, Groq, Together, Fireworks, OpenRouter, Bedrock, Ollama, vLLM.

- BYO keys per org, encrypted at rest, masked, testable.
- Task→model routing, fallback chain, token budgets, response cache.
- Local mode for reproducible/offline research.

### 12.2 Assistant tools

`get_run_summary`, `get_platform_breakdown`, `search_reviews`, `top_flagged_reviews`, `explain_signal`, `compare_runs`, `get_coverage`.

- Streams tokens; tool calls render as structured cards.
- Every numeric claim cites review IDs or run IDs.
- Review text is untrusted input; prompt-injection defenses; PII redaction before external calls.

### 12.3 Guardrail

**The LLM never produces the risk score.** Scoring is deterministic, pinned, calibrated. The LLM explains and navigates.

---

## 13. Frontend

### 13.1 Brand assets (implemented)

| Asset | Path | Use |
|---|---|---|
| Full logo | `frontend/public/brand/cineverity-logo.png` | Landing hero, footer, exports |
| Mark (circular) | `frontend/public/brand/cineverity-mark.png` | Navbar, avatars |
| App icon | `frontend/app/icon.png` | Favicon, PWA |
| Apple icon | `frontend/app/apple-icon.png` | iOS home screen |
| OG image | `frontend/app/opengraph-image.png` | Social previews |
| Twitter image | `frontend/app/twitter-image.png` | Social previews |
| Source of truth | `docs/images/cinema-logo.png` | README |

Rules: never recolor, stretch, or crop the mark into the wordmark; minimum mark size 24 px; clear space ≥ 25 % of mark height; dark surfaces use the logo as-is (it has its own light outline); alt text "Cineverity — Review Authenticity".

### 13.2 Pages

```text
/                 Marketing + live public stats + methodology link
/login            OIDC + magic link
/app              Dashboard: runs, watchlist, trend sparklines, usage
/app/new          Wizard: resolve → confirm → sources → depth → estimate
/app/runs/[id]    Live: timeline, score + CI + coverage, platforms, explorer, clusters, export
/app/compare      Run/platform diff
/app/monitors     Watchlists, schedules, alerts
/app/datasets     Snapshots, Parquet/CSV, DOI metadata
/app/benchmark    Leaderboard + model cards
/app/settings     Org, members, API keys, AI providers, quotas
/methodology      Public, versioned, citable
/r/[token]        Shareable report
```

### 13.3 Run page components

Stage timeline · score gauge with CI · coverage panel · per-platform cards · signal waterfall · timeline histogram (release-relative) · review explorer (server-side pagination, filters, virtualized) · evidence drawer · cluster view · export dialog.

### 13.4 UX requirements

- Every state designed: loading, skeleton, empty, partial, degraded, error.
- Keyboard-first; command palette; WCAG 2.2 AA; charts have table alternatives.
- LCP < 2.5 s, INP < 200 ms, CLS < 0.1, initial JS < 200 KB gzip.
- i18n EN + HI at launch; ICU messages.

### 13.5 Liquid Glass

Accent only: top bar, sidebar, modals, AI dock, hero, toasts. Solid surfaces behind all data. Fallbacks for `prefers-reduced-transparency`, `prefers-contrast`, low memory. Max 2–3 glass surfaces visible.

---

## 14. Security, privacy, legal

- OIDC + magic links; short sessions; CSRF protection.
- Orgs, RBAC (owner/admin/member/viewer), server-side scoping.
- Scoped API keys (hashed, prefix display, rotation, revocation).
- Quotas + Redis token bucket; `X-RateLimit-*`; `Retry-After`.
- SSRF protection for user URLs (block private ranges, DNS rebinding).
- No secrets in bundles; remove `NEXT_PUBLIC_API_KEY`.
- `pip-audit`, `npm audit`, Trivy, Semgrep in CI.
- Audit log; backups + restore drills.
- Privacy: hashed authors, 90-day default retention for raw text, GDPR/DPDP erasure, no external LLM calls without opt-in, DPIA before public launch, documented lawful basis per data category.
- Legal: per-source compliance registry, legal review before public launch, "risk signal, not proof" language, no public accusations against individuals, vulnerability-disclosure policy.

### 14.1 Threat model

| Threat | Vector | Control |
|---|---|---|
| Cross-tenant data access | IDOR on `run_id`, `review_id`, export tokens | RLS + server-side org scoping + object-level authz tests |
| SSRF | User-supplied review URL | Scheme allowlist (`http/https`), resolve DNS then block RFC1918/loopback/link-local/metadata IPs, re-check on redirect, no `file://` |
| Authz bypass | Role confusion, missing check on nested routes | Central policy function, deny-by-default, route inventory test |
| Prompt injection | Review text instructing the assistant | Text is data, never instructions; tools are allowlisted; no tool takes free-form SQL or URLs |
| Data exfiltration via export | Large exports, share links | Scoped tokens, expiry, per-org export quota, audit log |
| API abuse | Credential stuffing, scraping our API | Rate limits, key scoping, anomaly alerts, Cloudflare/Caddy rules |
| Supply chain | Malicious dependency, base image | Pinned versions, lockfiles, SBOM, Trivy, cosign verification |
| Secret leakage | Env dumps, logs, bundles | Secret manager, log redaction, `gitleaks` in CI, no `NEXT_PUBLIC_*` secrets |
| XSS | Review text rendered in UI/PDF | Escape by default, CSP with nonces, no `dangerouslySetInnerHTML` without sanitisation |
| CSRF | Cookie-based session | SameSite=Lax, CSRF token on state-changing requests |
| DoS via expensive run | Many large runs | Per-org concurrency cap, `max_reviews`, queue backpressure |

**Tenancy is enforced twice:** RLS in Postgres and a scoping check in the repository layer. A test must prove that org A cannot read org B's run by ID, by review ID, and by export token.

**Security headers (Caddy):** `Strict-Transport-Security`, `Content-Security-Policy` (nonce-based, no `unsafe-inline`), `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`.

### 14.2 Publication policy, corrections and appeals

This product assigns a risk number to a named film. That creates a real obligation to be correctable, and it is the section most likely to be missing from a technical plan.

**Publication rules**

1. Aggregate-first: publish platform and overall risk, counts, CIs, coverage, and top signal categories.
2. Evidence snippets: under 25 words, attributed to platform and date, never to an individual.
3. No claim of intent: "elevated coordination risk", never "the producer bought reviews".
4. Coverage is printed next to the number, always. A score without coverage is not publishable.
5. Methodology version and model versions are cited in the report.
6. Right of reply: a named film's distributor or the platform can request a review of a published finding. Requests are logged in `corrections`.
7. Embargo-free by default; if a partner requests pre-publication review, that is recorded and does not change the number.

**Corrections workflow**

```text
request → triage (5 business days) → investigation → decision
        → if upheld: re-run with corrected inputs, publish v+1 with changelog
        → if rejected: written reason recorded, same version stands
```

- SLA: acknowledge in 2 business days, decide in 10.
- Every published report carries `version` and a `changelog` the public can read.
- A correction never edits a past report in place; it supersedes it.
- Repeated, substantiated corrections trigger a methodology review, not just a data fix.

**Legal posture**

- Jurisdiction: India (defamation, IT Act intermediary rules) plus the operator's jurisdiction; reviewed before public launch.
- The risk score is an opinion based on disclosed method, not a statement of fact about any person.
- No individual is named as fake, ever. This is a hard product constraint, not a nicety.
- Terms, privacy policy, DPA template, and a subprocessor list are required before signup opens.

---

## 15. Testing and evaluation

| Layer | Tool | Gate |
|---|---|---|
| Unit | pytest / Vitest | 80 % on engine and API |
| Parser fixtures | pytest + saved HTML/JSON-LD | Every source adapter |
| Integration | Testcontainers (PG, Redis) | Every PR |
| Contract | Schemathesis | Every PR |
| E2E | Playwright | Critical flows |
| Accessibility | axe-core | Every PR |
| Load | k6 | Pre-release |
| Security | pip-audit, npm audit, Trivy, Semgrep | Every PR |
| ML | golden set + benchmark harness | Model changes |

**Critical E2E flows:** resolve title → run → stream → explore reviews → open evidence → export → share. Create API key → call API. Monitor → scheduled run → alert.

**ML evaluation:** precision/recall/F1/AUC/PR-AUC, calibration (ECE/Brier), per language and platform, robustness to paraphrase/translation/length, and a held-out Indian film set.

### 15.1 Test data and fixtures

Live sources are unreliable, rate-limited, or blocked. Tests cannot depend on them.

| Fixture class | Contents | Location | Rule |
|---|---|---|---|
| Parser fixtures | One saved HTML/JSON payload per source page variant, with the fetch date in the filename | `backend/tests/fixtures/<source>/` | Never edited to make a test pass; add a new fixture |
| API fixtures | Recorded TMDB/Reddit/YouTube JSON responses, truncated to 3 items | `backend/tests/fixtures/api/` | Personal data removed |
| Synthetic Indian corpus | ~2,000 generated reviews across en/hi/hinglish/ta with known labels, including brigades, templates, duplicates, and negative controls | `backend/tests/corpus/` | Seeded, versioned, regenerable |
| Misclassification traps | Sarcasm, genuine hype, translated reviews, short one-liners, emoji-only | `backend/tests/corpus/traps/` | Must not be flagged |
| Title fixtures | 12 Indian titles with staggered releases, remakes, and one overseas-first release | `backend/tests/fixtures/titles/` | Covers the ambiguity cases |

The synthetic corpus is how P1 ships before P2's models exist: it gives the engine something to be wrong about, with a fixed answer key.

### 15.2 Frontend testing

| Layer | Tool | Gate |
|---|---|---|
| Component | Vitest + Testing Library | Every component with logic |
| Accessibility | axe-core in Vitest and Playwright | No serious/critical violations |
| Visual | Playwright screenshots for the run page states | Changed only with review |
| Contract | Generated types from OpenAPI, typecheck in CI | No `any` on API boundaries |

States that must have a test: loading, empty, partial, degraded, error, insufficient coverage, cancelled.

### 15.3 Evaluation protocol

- **Split by title**, never by review. Reviews of the same film leak style, cast names, and release context.
- Temporal split for the temporal signals: train on older releases, test on newer.
- Report per language: `en`, `hi`, `hinglish`, `ta`, `te`, `mixed` — never a single pooled number.
- Golden set frozen with a hash; any change requires a new version and a note.
- Every model change ships with a before/after table on the same golden set.

---

## 16. Ops and CI/CD

- Multi-stage images; `uv` + `uv.lock`; `npm ci`.
- CPU-only ONNX inference; no CUDA in API/worker images.
- Target: API < 800 MB, worker < 1.2 GB, web < 300 MB.
- CI must **import and boot the app**; migration check; image scan; sign with cosign.
- Environments: dev (Compose), staging, prod.
- OTel traces, Sentry, Prometheus, Grafana, structured JSON logs with run IDs.
- Alerts: run failure rate, queue depth, p95 latency, error budget.

### 16.1 SLOs and non-functional requirements

| Property | Target | Measured by |
|---|---|---|
| API availability | 99.5 % monthly | Uptime probe |
| Web availability | 99.0 % monthly | Uptime probe |
| API read p95 | < 300 ms | OTel histogram |
| API write p95 | < 500 ms | OTel histogram |
| SSE event delivery p95 | < 1 s from emit | Event timestamps |
| Run completion p95 (≤ 2,000 reviews) | < 5 min | `runs.finished_at − started_at` |
| Concurrent runs | 20 without degradation | k6 |
| Max reviews per run | 10,000 (hard cap) | API validation |
| Max concurrent runs per org | 3 (configurable) | Queue |
| RPO | ≤ 1 h (WAL archiving) | Restore drill |
| RTO | ≤ 4 h | Restore drill |
| Raw text retention | 90 days default | Retention job |
| Log retention | 30 days | Log store |
| Backup encryption | AES-256, keys in KMS | Config audit |
| Cost per 2,000-review run | ≤ US$0.40 | `usage_events` |

### 16.2 Observability contract

Every request and job carries `request_id` and `run_id`. Every stage emits a span with `stage`, `source`, `duration_ms`, `count`, `status`. Dashboards: run throughput, per-source yield and block rate, queue depth, p95 latency, model score distribution, calibration drift, cost per run.

Alerts (page vs ticket):

| Alert | Threshold | Severity |
|---|---|---|
| Run failure rate | > 5 % over 15 min | Page |
| Queue depth | > 50 for 10 min | Page |
| API p95 | > 1 s for 10 min | Page |
| Source block rate | > 50 % for 1 h | Ticket |
| Score distribution shift | PSI > 0.2 week-over-week | Ticket |
| Calibration drift | ECE > 0.10 on a rolling sample | Ticket |
| Cost anomaly | Run cost > 3× median | Ticket |

### 16.3 Environments and release

| Environment | Purpose | Data | Deploy |
|---|---|---|---|
| dev | Local Compose | Synthetic | On demand |
| staging | Pre-prod, real sources with low limits | Anonymised | Every merge to `main` |
| prod | Public | Real | Tagged release, manual approval |

Release: semver, `CHANGELOG.md`, migration-first deploy, feature flags for anything user-visible, rollback = previous image + reversible migration.

---

## 17. Delivery phases

| Phase | Duration | Deliverables |
|---|---|---|
| P0 | 3–5 d | Boot fix, pinned deps, CI boot test, test harnesses, plan verifier, slim images, source isolation, OMDb correction |
| P1 | 3–4 wk | Schema v2, resolver, planner, India adapters, time/release model, baselines, per-review signals + API conventions, run page with SSE, review explorer |
| P2 | 3–4 wk | Trained/calibrated classifier, multilingual sentiment, clustering, baselines, calibration, drift monitoring, model governance, replay, methodology, benchmark |
| P3 | 4–5 wk | Auth/orgs/keys, billing, compare, monitors, webhooks, exports, datasets, public reports, corrections/appeals, AI assistant with tools |
| P4 | 2–3 wk | Pen test, SBOM/signing, load tests, observability, legal pages, cost controls, staging → prod, runbooks |

### 17.1 Fastest path to "Jawan works"

The shortest sequence that produces a demonstrable, defensible result — roughly two weeks, and it does not depend on any blocked source being solved:

| Step | Tasks | Days | What it proves |
|---|---|---|---|
| 1. Stabilize | P0-01…P0-18 | 4–5 | Fresh clone boots; CI catches regressions and plan drift |
| 2. Resolve + plan | P1-02, P1-03, P1-04 | 3 | "Jawan" fans out to the right sources instead of TMDB only |
| 3. Time + baselines | P1-34, P1-36 | 2 | Release windows and cohort priors are real, not assumed |
| 4. Per-review core | P1-05, P1-06, P1-14, P1-15, P1-21, P1-22, P1-37 | 6 | Each review has a risk score, reasons, and an honest CI; coverage is explicit |
| 5. Renderer + coverage | P1-28, P1-29, P1-32, P1-40 | 4 | JS-rendered pages parse; BMS is understood, permitted, or visibly `blocked`; bad rows are quarantined |
| 6. Access track (parallel) | P1-31, P1-33 | — | BMS/IMDb outcome is an agreement, not a workaround |

Exit demo: **"Jawan" → ~800 reviews from Reddit, YouTube and TMDB → per-review risk with evidence → platform cards → BMS shown as `blocked` with the reason.** Every number traceable, every gap visible.

### 17.2 Dependency map

The critical path — anything on it delays the phase gate.

```text
P0-01 boot fix ──► P0-04 CI boot ──► P0-05 source isolation ──┐
                                                               ▼
P1-01 schema v2 ──► P1-02 resolver ──► P1-03 planner ──► P1-05 orchestration
                                                               │
                     P1-07 normalization ◄────────────────────┘
                            │
                            ▼
                  P1-14 signals ──► P1-15 per-review risk ──► P1-21 aggregation
                            │                                        │
        P1-34 time/release ─┘                                        ▼
                                                        P1-22 reviews API ──► P1-25 run page
                                                                     │
P1-36 baselines ─────────────────────────────────────────────────────┘
```

| Task | Blocked by | Blocks |
|---|---|---|
| P1-01 schema | P0-01 | everything in P1 |
| P1-02 resolver | P1-01 | P1-03, P1-04 |
| P1-03 planner | P1-02 | P1-08…P1-13 |
| P1-05 orchestration | P1-01, P0-05 | P1-24, P1-25 |
| P1-07 normalization | P1-01 | P1-14 |
| P1-14 signals | P1-07 | P1-15 |
| P1-21 aggregation | P1-15, P1-36 | P1-22 |
| P1-25 run page | P1-22, P1-24 | P1-27 |
| P2-03 classifier | P2-01, P2-02 | P2-08 |
| P2-08 weights | P2-03, P2-11 | P2-12 |
| P3-01 auth | P1-04 | P3-02…P3-12 |

Rules: no task starts before its blockers are `[x]`; parallel-safe work is limited to docs, fixtures, partnership outreach, and the AI gateway.

---

## 18. Master checklist

### P0 — Stabilize (3–5 days)

- [x] **P0-01** Fix `selectolax` import: `from selectolax.lexbor import LexborHTMLParser as HTMLParser` with fallback to `selectolax.parser`. Files: `backend/app/scrapers/scraped_sources.py`. Accept: backend and worker start with selectolax 1.x; `/health` 200.
- [x] **P0-02** Pin Python deps and add `uv.lock`; remove unused OpenAI/LangChain/LangGraph/Langfuse/Playwright/BeautifulSoup unless used. Accept: clean install resolves in < 3 min; image < 1.5 GB.
- [x] **P0-03** Frontend: `npm ci` in Dockerfile; upgrade Next to a patched 14.2.x/15.x; commit lockfile. Accept: `npm audit` has no high/critical.
- [x] **P0-04** CI imports the app and runs a boot smoke test (`python -c "from app.main import app"`, health check). Accept: CI fails on import error.
- [x] **P0-05** Per-source isolation: `gather(return_exceptions=True)`, per-source timeout, record failures. Accept: one blocked source still completes a run.
- [x] **P0-06** OMDb: stop synthesizing reviews; store provider ratings as baseline metadata. Accept: no pseudo-review text in `reviews`.
- [x] **P0-07** Move robots fetch off the event loop; cache per domain with TTL. Accept: no blocking call in async path.
- [x] **P0-08** Remove `NEXT_PUBLIC_API_KEY` from the client; proxy through a server route or use session auth. Accept: bundle contains no API key.
- [ ] **P0-09** Apply rate limiting to public endpoints; authenticate `/metrics` or bind it internally. Accept: 429 works; metrics not public.
- [ ] **P0-10** Add `.env` validation and startup checks (DB, Redis, model availability). Accept: misconfig fails fast with a clear message.
- [ ] **P0-11** Fix the empty platform chart (correct Recharts gradient/defs placement, explicit height). Accept: chart renders with data.
- [ ] **P0-12** Delete dead code: `ReviewPayload` if unused, `AnalyzeRequest.platforms` or implement it, unused cache helper. Accept: grep-clean; tests pass.
- [x] **P0-13** Brand integration: logo assets, navbar mark, hero logo, favicon, OG image, metadata. Accept: build passes; assets return 200; README logo unchanged.
- [x] **P0-14** Add `docs/IMPLEMENTATION_PLAN.md` and link from README/UPGRADE_PLAN. Accept: docs discoverable.
- [ ] **P0-15** Frontend test harness: Vitest + Testing Library + axe, wired into CI. Accept: `npm test` runs and fails on a deliberately broken assertion.
- [ ] **P0-16** Backend test harness: `backend/tests/` with `fixtures/`, pytest config, coverage report. Accept: `pytest` collects tests for every module touched in P0; coverage printed.
- [ ] **P0-17** Run `scripts/verify_plan.py` in CI and pre-commit. Accept: CI fails on a task without an `Accept:` clause or a broken cross-reference.
- [ ] **P0-18** `.env.example` parity: every setting in `backend/app/core/config.py` documented; test asserts parity. Accept: no undocumented setting; no documented setting that the code ignores.

### P1 — India-first analysis core (3–4 weeks)

- [ ] **P1-01** Alembic migration 0002: `titles`, `runs`, `run_stages`, `run_events`, `sources`, `review_signals`, `review_flags`, `clusters`, extend `reviews` (`script`, `verified`, `city`, `release_relative_hours`, `rating_scale`, `cluster_id`, `author_hash`). Accept: upgrade/downgrade clean on empty DB.
- [ ] **P1-02** Title resolution service: TMDB search + year/language/release date; URL → platform + title extraction. Accept: "Animal" returns the 2023 Hindi film first; ambiguous input returns candidates.
- [ ] **P1-03** Source planner: name vs URL; language-aware Indian source set; per-source enable flags. Accept: "Jawan" plans BMS/IMDb/TOI/Koimoi + API sources; unknown title errors clearly.
- [ ] **P1-04** `POST /api/v1/titles/resolve` + `POST /api/v1/runs` with idempotency. Accept: OpenAPI schema valid; duplicate key returns same run.
- [ ] **P1-05** Run stage orchestration with Redis Streams and per-stage events. Accept: events replayable with `Last-Event-ID`.
- [ ] **P1-06** Coverage model: per-source success/failure/skip, partial results, aggregate `status`. Accept: blocked source shows `failed` and the run still completes.
- [ ] **P1-07** Normalization v1: script detection, rating scale, relative timestamps, author hash, verified flag. Accept: unit tests on 20 fixtures.
- [ ] **P1-08** TMDB adapter v2: `/reviews` pagination, language, timestamps. Accept: 100+ reviews for a popular title.
- [ ] **P1-09** Reddit adapter v2: multi-subreddit (`bollywood`, `IndianCinema`, `kollywood`, `tollywood`, `MalayalamMovies`), comments as reviews with timestamps. Accept: 50+ items for a 2023 release.
- [ ] **P1-10** YouTube adapter: trailer comments via Data API, quota-aware, timestamps. Accept: comments persisted with `posted_at`.
- [ ] **P1-11** IMDb adapter: resolve title ID; parse reviews only where policy permits; otherwise use the research corpus. Accept: adapter fails soft with a coverage note.
- [ ] **P1-12** BookMyShow adapter: JSON/HTML parse behind a compliance flag; rating, date, verified if exposed. Accept: fixture-based tests; disabled by default until access is confirmed.
- [ ] **P1-13** TOI / Koimoi / Bollywood Hungama adapters with fixtures and timestamps. Accept: each parses ≥ 10 reviews from saved pages.
- [ ] **P1-14** Per-review signal computation and persistence (`review_signals`, `review_flags`). Accept: every stored review has at least S1–S3.
- [ ] **P1-15** Per-review risk with coverage-aware weights (missing ≠ 0). Accept: unit tests prove renormalization.
- [ ] **P1-16** S3 template library v1 for Indian PR phrases (EN/Hinglish/Devanagari). Accept: ≥ 60 phrases; precision checked on a labeled sample.
- [ ] **P1-17** S4 temporal v1: pre-release share, burst z-score, release-relative histogram. Accept: detects a synthetic burst fixture.
- [ ] **P1-18** S5 mismatch v1: normalized rating scale + language-aware sentiment stub (interim lexicon per language). Accept: "10/10 bakwas" flagged.
- [ ] **P1-19** S8 divergence as signal; remove the score penalty. Accept: divergence no longer lowers the score directly.
- [ ] **P1-20** S9 language-mix anomaly v1 against the title's language. Accept: synthetic mixed-language spike detected.
- [ ] **P1-21** Aggregation v2: per-review → per-platform → overall, CI via bootstrap, bands, `insufficient_coverage`. Accept: same input produces stable scores with seed.
- [ ] **P1-22** API: `GET /runs/{id}/reviews` (cursor pagination, filters), `GET /runs/{id}/reviews/{rid}`. Accept: 10k-row run paginates in < 300 ms.
- [ ] **P1-23** Explanations: reason codes, evidence spans, top-3 per review; run-level waterfall. Accept: every risk > 50 has ≥ 1 evidence item.
- [ ] **P1-24** SSE endpoint + client hook. Accept: UI updates within 1 s of an event.
- [ ] **P1-25** New run page: resolve/confirm, live timeline, score + CI + coverage, platform cards, review explorer, evidence drawer. Accept: a real Indian title completes end-to-end.
- [ ] **P1-26** Export CSV of reviews with signals. Accept: file opens and matches the API.
- [ ] **P1-27** E2E test: title → run → stream → explore → evidence. Accept: passes in CI against Compose.
- [ ] **P1-28** Renderer service: `BrowserBackend` interface with `http` and `playwright` backends; embedded-JSON extraction (`__NEXT_DATA__`, JSON-LD, XHR payloads); stored HTML snapshot hash. Accept: a JS-rendered page parses without DOM selectors.
- [ ] **P1-29** Coverage states (`ok`, `partial`, `blocked`, `not_authorized`, `skipped`) surfaced in the run UI. Accept: blocked sources are visible and never silently omitted.
- [ ] **P1-30** (Optional, decision-gated) Vendor browser backend registered behind a per-domain allowlist, default off, `legal_basis` required, isolated container, fetch audit log. Accept: cannot be enabled without an allowlist entry and a recorded basis.
- [ ] **P1-31** Access matrix + per-source compliance rows for BMS, IMDb, Letterboxd, RT. Accept: every source has `license_status`, `robots_policy`, `tos_url`, `owner`, `reviewed_at`.
- [ ] **P1-32** BMS JSON discovery spike: identify whether reviews arrive as an XHR/embedded JSON payload; document endpoint shape, parameters, auth/consent requirements, and ToS position. Accept: written finding, no bulk pagination beyond what policy allows.
- [ ] **P1-33** Partnership kit: methodology one-pager, data-protection note, request email, data-terms draft; outreach sent and outcomes logged. Accept: `docs/partners/*` complete; at least one request sent per priority source.
- [ ] **P1-34** Time and release calendar: `title_releases`, `timestamp_precision`, `release_basis`, IST analysis windows, no naive datetimes. Accept: the three §8.1 timezone tests pass; grep finds no `DateTime(` without `timezone=True`.
- [ ] **P1-35** Embeddings: write to `review_embeddings` with an active-model tag and use the vector path in S2. Accept: embedding written per review; cosine query returns expected neighbours on a fixture.
- [ ] **P1-36** Baseline bootstrap v0: `baselines` table, global + language priors, hierarchical fallback, `available=0` when absent. Accept: S6/S9 report `available=1` with `baseline_source` on a 2023 title; `available=0` on an unknown cohort.
- [ ] **P1-37** Statistical validity: cluster bootstrap over authors and clusters, permutation test for S8, BH FDR helper. Accept: clustered synthetic input yields a wider CI than i.i.d. input; S8 test returns p and effect size.
- [ ] **P1-38** Job semantics (§11.4): retries, DLQ, cancellation, priorities, heartbeats, stuck detection. Accept: killing a worker mid-run leaves no stuck run; cancel is observed within 5 s.
- [ ] **P1-39** API conventions (§6.5): problem+json, cursor pagination, idempotency store, ETag, rate-limit headers. Accept: contract test per convention; replaying a key returns a byte-identical body.
- [ ] **P1-40** Data quality gate (§8.2) with quarantine reasons and counts surfaced. Accept: eight malformed fixtures each quarantined with the correct reason; counts appear in `run_stages`.
- [ ] **P1-41** Review identity and lifecycle: `identity_key`, `content_hash`, `first_seen_at`, `last_seen_at`, `is_deleted`. Accept: a re-run with one edited and one removed review reports both changes.
- [ ] **P1-42** Language ID v1: script-aware detection plus IndicLID/fastText fallback and an explicit `mixed` class. Accept: Hinglish and Devanagari fixtures labelled correctly; per-class accuracy reported.
- [ ] **P1-43** Transliteration matching for cross-script duplicates (Roman ↔ Devanagari). Accept: a translated pair clusters in a fixture test.
- [ ] **P1-44** Synthetic India corpus and misclassification traps (§15.1). Accept: corpus committed, seeded, regenerable; engine tests run with no network.
- [ ] **P1-45** External API quota budgeting (TMDB/Reddit/YouTube): daily budget, response cache, graceful degradation. Accept: simulated quota exhaustion marks `rate_limited` and the run still completes.

### P2 — Engine credibility (3–4 weeks)

- [ ] **P2-01** Annotation tool + schema (label: organic / deceptive / uncertain; reason codes). Accept: 500-review pilot labeled with κ ≥ 0.6.
- [ ] **P2-02** Training pipeline: data loaders, splits, seeds, config capture. Accept: reproducible training run.
- [ ] **P2-03** Deceptive classifier v1 (EN) + multilingual v1 (HI/mixed); ONNX export. Accept: AUC ≥ 0.85 on held-out; ECE ≤ 0.08.
- [ ] **P2-04** Calibration (temperature/isotonic) and model card. Accept: reliability curve published.
- [ ] **P2-05** Sentiment/ABSA model replacing the lexicon; per-language evaluation. Accept: F1 ≥ 0.80 on the film review test set.
- [ ] **P2-06** Near-duplicate clustering at scale (MinHash LSH + pgvector). Accept: 10k reviews clustered < 60 s.
- [ ] **P2-07** S6 rating distribution + cohort baselines. Accept: baseline computed per language × genre.
- [ ] **P2-08** Learned aggregation weights (constrained logistic) vs priors; keep linear baseline. Accept: benchmark improvement documented.
- [ ] **P2-09** S7 author concentration + S10 verified ratio + S11 brigade v1. Accept: unit tests on synthetic cohorts.
- [ ] **P2-10** S12 coordination graph + component summary. Accept: graph build < 10 s for 10k reviews.
- [ ] **P2-11** Evaluation harness + golden set + public benchmark page. Accept: one command reproduces metrics.
- [ ] **P2-12** Model registry, version pinning in runs, rollback path. Accept: run manifest lists exact versions.
- [ ] **P2-13** Methodology page (versioned, citable) with limitations. Accept: published at `/methodology`.
- [ ] **P2-14** Adversarial checks: paraphrase, translation, length shift, emoji padding. Accept: report per attack.
- [ ] **P2-15** Drift monitoring: score distribution PSI, calibration drift, alert thresholds wired to §16.2. Accept: synthetic drift trips the alert in a test.
- [ ] **P2-16** Leakage controls: split by title, temporal split, frozen golden-set hash. Accept: protocol documented; metrics reported per split.
- [ ] **P2-17** Training-data licence register with provenance per dataset. Accept: every dataset has a licence, a use basis, and a register row.
- [ ] **P2-18** Model governance: model card and approval record required before production. Accept: deploy refuses a model without `approved_by`.
- [ ] **P2-19** Replay/backfill: rescore historical runs under a new model without mutating originals. Accept: replay writes new `run_scores` rows; the original run still reproduces.

### P3 — Product and research depth (4–5 weeks)

- [ ] **P3-01** Auth: OIDC + magic link; sessions. Accept: login/logout/me work.
- [ ] **P3-02** Orgs, memberships, RBAC. Accept: cross-org access denied by test.
- [ ] **P3-03** Scoped API keys + quotas + usage metering. Accept: revoked key fails; quota returns 429.
- [ ] **P3-04** Dashboard, wizard, command palette, settings. Accept: new user completes a run unaided.
- [ ] **P3-05** Compare view (multi-run/platform). Accept: diff renders with CIs.
- [ ] **P3-06** Monitors + schedules + email/webhook alerts. Accept: scheduled run fires and alerts.
- [ ] **P3-07** Exports: CSV, Parquet, PDF report. Accept: PDF includes score, CI, coverage, top evidence.
- [ ] **P3-08** Public report pages `/r/[token]` with expiry. Accept: revocable, no PII.
- [ ] **P3-09** Datasets: versioned snapshots + DOI metadata. Accept: export imports back.
- [ ] **P3-10** AI gateway + provider settings + chat tools. Accept: two providers work via one interface.
- [ ] **P3-11** Audit log + admin views. Accept: sensitive actions recorded.
- [ ] **P3-12** i18n EN/HI. Accept: all UI strings externalized.
- [ ] **P3-13** Billing/metering: plans, quotas, Stripe or invoice-only. Accept: plan limit enforced; metered usage exported.
- [ ] **P3-14** Corrections and appeals workflow (§14.2) with SLA tracking. Accept: request → decision → changelog demonstrated end to end.
- [ ] **P3-15** Publication policy, right of reply, report versioning. Accept: policy page live; every report carries a version and changelog.
- [ ] **P3-16** Webhooks with signing, retries and replay. Accept: a test endpoint receives a verified signed event.
- [ ] **P3-17** Notification delivery: email provider, templates, unsubscribe. Accept: a monitor alert is delivered to a test inbox.
- [ ] **P3-18** Public status page and incident communication template. Accept: status page live; template approved.
- [ ] **P3-19** Data residency decision (DPDP) and deployment topology. Accept: documented; implemented if the decision requires it.
- [ ] **P3-20** Onboarding, in-app docs, support channel, product analytics. Accept: activation funnel instrumented from signup to first completed run.

### P4 — Hardening and launch (2–3 weeks)

- [ ] **P4-01** Security review + fixes (SSRF, authz, injection, secrets). Accept: no high findings.
- [ ] **P4-02** Load test: 50 concurrent runs, API read p95 < 300 ms and write p95 < 500 ms. Accept: SLO report matches §16.1.
- [ ] **P4-03** Observability: traces, dashboards, alerts, runbooks. Accept: on-call runbook exists.
- [ ] **P4-04** Legal pages + source compliance review. Accept: sign-off recorded.
- [ ] **P4-05** Backup/restore drill. Accept: RPO/RTO measured.
- [ ] **P4-06** Staging → production deploy. Accept: smoke tests pass.
- [ ] **P4-07** Onboarding docs + methodology + FAQ. Accept: external researcher completes a study.
- [ ] **P4-08** External penetration test and remediation. Accept: report received; all high findings fixed and retested.
- [ ] **P4-09** SBOM, image signing, provenance verification in deploy. Accept: deploy refuses an unsigned image.
- [ ] **P4-10** Cost review and per-run budget enforcement. Accept: cost dashboard live; an outlier run raises an alert.
- [ ] **P4-11** Trademark/brand clearance and public legal pages (ToS, privacy, DPA). Accept: pages live; sign-off recorded.
- [ ] **P4-12** Launch checklist: DNS, TLS, SPF/DKIM/DMARC, robots, sitemap, consent banner, backup keys. Accept: checklist signed with evidence.

---

## 19. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Indian platforms block automation | Core data gap | Partner/licence; API-first; user-supplied URLs; coverage transparency |
| No public Indian labeled dataset | Model quality | Annotation tool; transfer from YelpCHI/OpSpam; weak supervision; active learning |
| Hinglish/code-mix NLP | Misclassification | Multilingual models; script-aware features; per-language evaluation |
| Public claims about named films | Legal | Risk language, aggregate-first, legal review, no individual accusations, corrections workflow (§14.2) |
| Solo bandwidth | Delay | Phase gates; MVP discipline; buy vs build; dependency map (§17.2) |
| Gaming of published weights | Score inflation | Versioned weights; held-out evaluation; rotate features; adversarial checks |
| Glass UI performance | UX | Accent-only; fallbacks; caps |
| No baseline data at launch | S4/S6/S9 silently wrong | `available=0` until P1-36; hierarchical shrinkage; baseline version in the manifest |
| Overconfident statistics | False findings, credibility loss | Cluster bootstrap, FDR control, effect-size threshold, bands not decimals (§10.8) |
| Defamation / platform backlash | Existential for a research brand | No individual accusations; right of reply; corrections SLA; counsel before publication |
| Cost runaway (APIs, LLM) | Margin collapse | Per-run budget, quota budgeting (P1-45), cost alert (P4-10) |
| Key-person dependency | Continuity | Runbooks, ADRs, reproducible manifests, no undocumented manual steps |
| Model drift after release | Quietly wrong scores | PSI and calibration drift alerts (§16.2, P2-15) |
| Data-residency breach (DPDP) | Regulatory | Residency decision (P3-19) before public launch |
| Reputational attack on the score itself | Loss of trust | Published methodology, versioned reports, open benchmark, correction changelog |
| Over-reliance on one source | Bias | Coverage-weighted aggregation; minimum two independent sources for a headline score |

---

## 20. Open decisions

1. **Hosting:** Fly/Railway vs VPS + Compose.
2. **Access:** invite-only research beta vs public signup.
3. **Data:** confirm no-evasion rule; which API keys (TMDB, Reddit, YouTube, Trakt); pursue BMS/IMDb partnership?
4. **Publishing:** public datasets/DOI + benchmark, or private reports only.
5. **Languages:** EN + HI at launch, or EN first.
6. **AI providers:** which day one; local-only mode required?
7. **Design:** Liquid Glass as accent (recommended) or full direction.
8. **Billing:** card billing (Stripe) at launch, invoice-only, or free during research beta? Determines whether P3-13 is a build task or a deferred one.
9. **Residency:** must data stay in India (DPDP), or is a documented cross-border transfer with safeguards acceptable?
10. **Publication posture:** open public reports with right of reply, or client-only reports until legal review is complete?
11. **Annotation budget:** paid annotators, in-house, or partner academics for the golden set? Determines P2-01 duration and κ target feasibility.
12. **Trademark:** is "Cineverity" cleared in the launch jurisdictions? Blocks P4-11.

---

## 21. Gap audit register

A second full pass over the plan, checking it against what a build actually requires rather than against its own outline. Each row is a gap that was found and closed in this revision, or one that is knowingly deferred.

### 21.1 Method

1. Read the plan against the primary flow (§1.2) and asked, for every arrow, "what is undefined here?"
2. Cross-checked every claim against the repository (tables, datetimes, routes, CI).
3. Enumerated the non-functional surface: time, money, failure, privacy, law, operations, statistics.
4. Ran structural checks (numbering, IDs, checkboxes, refs, links, assets, paths) and content checks (required topics, `Accept:` clauses, table shape).
5. Anything found is either fixed in this document or recorded as a deliberate deferral with an owner decision.

### 21.2 Gaps found and closed

| ID | Gap | Why it mattered | Now addressed in |
|---|---|---|---|
| G01 | No timezone model; code uses naive `DateTime` + `utcnow()` | Burst and pre-release signals are meaningless without a fixed timezone; naive timestamps shift by 5:30 in IST | §8.1, P1-34 |
| G02 | One `release_date` per film | Indian films have language versions, staggered regional rollout, overseas-first, OTT and re-release waves — a single date mislabels legitimate reviews as pre-release fraud | §8.1, `title_releases`, P1-34 |
| G03 | Relative timestamps treated as instants | "2 days ago" resolved to a point fabricates precision and corrupts burst z-scores | §8.1, `timestamp_precision`, P1-34 |
| G04 | No baseline source for S4/S6/S9 | Signals compare to a cohort that does not exist on day one; the usual shortcut is a fabricated prior | §10.7, `baselines`, P1-36 |
| G05 | Bootstrap resampled reviews i.i.d. | Reviews cluster by author and by near-duplicate text; naive CIs are too narrow | §10.8, P1-37 |
| G06 | No multiple-comparison control | Scanning titles/platforms manufactures findings | §10.8, BH FDR, P1-37 |
| G07 | `embeddings` table referenced but never defined; real table is `review_embeddings` | Migration would have created a phantom table; embeddings stored and never queried | §5.1, §5.5, P1-35 |
| G08 | No review identity or change tracking | Re-runs duplicate reviews; edits and deletions are invisible | §5.4, P1-41 |
| G09 | Scores were mutable; no versioned score | Changing a model silently rewrote history, breaking reproducibility | `run_scores`, P2-19 |
| G10 | No data-quality gate | Malformed rows entered the corpus and were scored | §8.2, P1-40 |
| G11 | No API error contract | Clients cannot distinguish retryable from permanent failures | §6.5, P1-39 |
| G12 | No pagination contract | Offset pagination over changing risk ordering duplicates and skips rows | §6.5, P1-39 |
| G13 | `Idempotency-Key` named but not designed | Double-submits create duplicate runs and double billing | §6.5, `api_idempotency`, P1-39 |
| G14 | Webhooks named but unspecified | Unsigned webhooks are spoofable; no retry means silent loss | §6.5, P3-16 |
| G15 | "Celery" with no delivery semantics | Poison messages, lost acks, and un-cancellable runs are the normal failure modes | §11.4, P1-38 |
| G16 | Tenancy enforced only in the repository layer | One missed filter is a cross-tenant breach | §5.2, §14.1 RLS, P3-02 |
| G17 | No threat model | Security review had nothing to review against | §14.1, P4-01 |
| G18 | No CSP or security headers | Stored XSS via review text is a live risk | §14.1 |
| G19 | No secret management or supply-chain attestation | Keys in env and unpinned images are the standard breach path | §14.1, P4-09 |
| G20 | No publication policy, corrections, or right of reply | The product scores named films; without a correction path the legal and reputational exposure is uncapped | §14.2, `corrections`, P3-14, P3-15 |
| G21 | No SLOs or NFR table | "Inside SLOs" was an exit gate with no numbers | §16.1 |
| G22 | No environment or release strategy | Staging was named but undefined; no rollback path | §16.3 |
| G23 | No drift monitoring | A model that decays silently is worse than no model | §16.2, P2-15 |
| G24 | Tests depended on live sources | CI cannot run against blocked, rate-limited sites | §15.1, P1-44 |
| G25 | Frontend had no test layer | The UI is where most of the product lives | §15.2, P0-15 |
| G26 | No leakage control | Splitting by review leaks title-specific style into the test set | §15.3, P2-16 |
| G27 | Training-data licences unrecorded | Model provenance is a legal requirement, not a nicety | P2-17 |
| G28 | No model governance | Anyone could ship a model with no card and no approval | P2-18, `approved_by` |
| G29 | No replay/backfill | Model improvements could not be applied to history without corrupting it | P2-19 |
| G30 | No billing or metering design | A SaaS without quotas cannot price, limit, or bill | P3-13 |
| G31 | No notification or status-page plan | Monitors that cannot alert are a dashboard | P3-17, P3-18 |
| G32 | No data-residency decision | India's DPDP regime may constrain where data lives | P3-19 |
| G33 | No onboarding or product analytics | Activation cannot be measured or improved | P3-20 |
| G34 | No cost guardrails | External APIs and LLM calls can run away per run | §16.1, P4-10 |
| G35 | No prior-art section | Reviewers will ask "how is this different from Fakespot?" | §1.3 |
| G36 | No success metrics | A plan without numbers cannot fail, so it cannot be managed | §1.4 |
| G37 | No explicit exclusions | Scope creep arrives as "obviously we also need…" | §1.5 |
| G38 | No definition of done | "Done" varied by task and by mood | §0 |
| G39 | No dependency map | Parallelising the critical path wastes the only resource | §17.2 |
| G40 | No migration reconciliation with the live schema | Migration 0002 could have duplicated tables | §5.5 |
| G41 | Language ID had no chosen model | `langdetect` cannot label Hinglish; the plan named no replacement | P1-42 |
| G42 | No transliteration matching | The same review in Roman and Devanagari does not cluster | P1-43 |
| G43 | No external API quota budget | TMDB/Reddit/YouTube limits are hit mid-run with no plan | P1-45 |
| G44 | No external penetration test | Internal review does not substitute for an adversary | P4-08 |
| G45 | No launch operations checklist | Email auth, DNS, TLS and consent are the classic launch-day omissions | P4-12 |
| G46 | No trademark or public legal pages | Brand risk and mandatory disclosures | P4-11 |
| G47 | Verifier checked structure only | A structurally valid plan can still be substantively empty | `scripts/verify_plan.py` content checks, P0-17 |

### 21.3 Gaps deliberately deferred

These are known, recorded, and waiting on a decision — not overlooked.

| Gap | Why deferred | Decision point |
|---|---|---|
| BMS/IMDb access outcome | External party; cannot be engineered | P1-31…P1-33, then P1-30 |
| Golden-set labels | Require annotation effort and a guideline | P2-01 |
| Hosting provider | Cost and compliance trade-off | §20 |
| Billing model (Stripe vs invoice) | Depends on access model (invite vs public) | P3-13 |
| Data residency | Depends on jurisdiction of launch | P3-19 |
| Publication legal review | Requires counsel, not code | P4-04, P4-11 |
| Mobile client | Explicitly out of scope for v1 | §1.5 |
| Web-series support | Same engine, different calendar and sources | Post-beta |

### 21.4 Contradictions found and fixed in this revision

| Contradiction | Fix |
|---|---|
| §7.5 appeared before §7.4 | Reordered; the verifier now checks section ordering |
| Plan said `embeddings`, code says `review_embeddings` | §5.5 records the reconciliation and pins the code name |
| Plan said tenancy is "enforced in the repository layer" while claiming SaaS isolation | Added RLS as a second, database-level control |
| `titles.release_date` singular vs. §8's release-window analysis | Removed from `titles`; added `title_releases` |
| "9 routes" in the verification record vs. 8 built routes | Corrected to the observed count |
| Task counts drifted after each edit | Verifier recomputes and the record is regenerated, not hand-maintained |

### 21.5 What this plan still cannot answer

Honest limits, so nobody mistakes the document for certainty:

1. **Whether BMS will grant access.** The plan is built to be useful either way; that is the most that can be promised.
2. **How good the classifier will be on Indian film reviews.** No public labelled corpus exists; the numbers in §1.4 are targets pending P2-01.
3. **Whether coordination signals are legally publishable in India.** That is a counsel question, gated at P4-04.
4. **Real-world base rates.** If manipulation is rarer than assumed, precision at the high band will be lower than target; the band thresholds therefore move with P2-11, not before.

---

## 22. Plan verification record

Verified on 2026-12-07 with `python3 scripts/verify_plan.py`.

| Check | Method | Result |
|---|---|---|
| Section numbering | Regex over `## N.` and `### N.M` headings | 0–22 contiguous, no duplicates |
| Task IDs | Extract `**P*-**`, compare per phase | 114 tasks, no duplicates, no gaps |
| Task distribution | Count per phase | P0 18 · P1 45 · P2 19 · P3 20 · P4 12 |
| Checkboxes | One open/done box per task ID | 114/114 (10 done, 104 open) |
| Acceptance clauses | Every task line contains `Accept:` | 114/114 |
| Required topics | Keyword groups for 22 non-functional areas | All present |
| Phase sections | Checklist section exists for P0–P4 | All present |
| Table shape | Consistent column count per table (escaped pipes excluded) | All valid |
| Section cross-refs | Resolve `§x.y` against both documents | All resolve |
| Task cross-refs | Every `P*-**` reference names a real task | All resolve |
| Markdown links | Relative link targets exist | All resolve |
| Brand assets | Files named in §13.1 exist | All present |
| Referenced paths | Existing code paths exist (planned paths excluded) | All present |
| Frontend | `npm run build` | Pass; 8 routes incl. icon/OG images |
| Asset serving | `next start` + HTTP probe | `/`, logo, mark, icon, OG all `200` |
| Documentation discoverability | README links to both plans and `docs/partners/` | Linked |

**Known non-issues:** line-number references such as `heuristics.py:12-17` are read as locations, not paths; Appendix D uses glob patterns; `backend/app/collectors/`, `backend/app/engine/`, `backend/app/renderer/`, `backend/tests/`, `docs/methodology.md` and `docs/partners/` are intentionally future paths.

**Re-run after any edit:** `python3 scripts/verify_plan.py`. CI enforces it from P0-17 onward.

---

## Appendix A — Indian PR/template phrase starter library (v1)

English: `blockbuster of the year`, `must watch`, `goosebumps guaranteed`, `best film of the decade`, `career best performance`, `family entertainer`, `paisa vasool`, `no words`, `screenplay is tight`, `BGM is terrific`, `book your tickets now`, `first day first show`, `housefull show`, `mass entertainer`, `watch it for the star`.

Hinglish: `paisa vasool`, `maza aa gaya`, `ekdum mast`, `full paisa vasool`, `blockbuster hai`, `zaroor dekho`, `family ke saath dekho`, `picture superhit hai`, `dhamaka`, `bhaukaal`.

Devanagari: `पैसा वसूल`, `ब्लॉकबस्टर`, `ज़रूर देखें`, `मज़ा आ गया`, `शानदार फिल्म`, `सुपरहिट`.

Structural markers: repeated emoji runs (`🔥🔥🔥`, `💯`, `👏👏`), booking links, hashtag stacks, `— Team <name>`, `Promoted`.

Detection rule: a phrase contributes only when it appears in a high-rating review, is rare in the cohort baseline, and co-occurs with at least one other signal. Single-phrase matches never flag a review alone.

## Appendix B — Hinglish normalization rules

- Token-level script detection; do not rely on document-level language ID.
- Roman-Hindi lexicon for common sentiment/rating words (`bakwas`, `bekar`, `faltu`, `zabardast`, `shandar`, `mast`, `wahiyat`).
- Transliteration map for matching duplicates across scripts (Roman ↔ Devanagari) using IndicTrans or a curated map.
- Emoji sentiment table; preserve emoji as features.
- Treat `mixed` as its own language class with its own baseline.

## Appendix C — URL patterns

| Platform | Pattern |
|---|---|
| IMDb | `imdb.com/title/tt\d+/reviews` |
| BookMyShow | `bookmyshow.com/movies/...` |
| TOI | `timesofindia.indiatimes.com/.../review/...` |
| Koimoi | `koimoi.com/reviews/...` |
| Bollywood Hungama | `bollywoodhungama.com/movie/.../reviews/...` |
| Reddit | `reddit.com/r/.../comments/...` |
| YouTube | `youtube.com/watch?v=...` |
| Letterboxd | `letterboxd.com/film/.../reviews/` |

## Appendix D — File map of planned changes

| Area | Files |
|---|---|
| Collection | `backend/app/scrapers/{base,api_sources,scraped_sources}.py`, new `backend/app/collectors/` |
| Renderer | new `backend/app/renderer/` (`backend.py`, `http.py`, `playwright.py`, `snapshot.py`), `docker-compose.yml` service |
| Engine | `backend/app/ml/*` → `backend/app/engine/{signals,scoring,calibration}.py` |
| Service | `backend/app/services/analysis_service.py` |
| API | `backend/app/api/routes/{analyze,chat}.py`, new `runs.py`, `reviews.py`, `sse.py` |
| Schema | `backend/app/db/models.py`, `backend/alembic/versions/0002_*.py` |
| Frontend | `frontend/app/{page,layout}.tsx`, `frontend/app/app/**`, `frontend/components/**`, `frontend/lib/api.ts`, `frontend/tests/**` |
| Tests | `backend/tests/{unit,integration,fixtures,corpus}/`, `frontend/tests/**` |
| Infra | `.github/workflows/ci.yml`, `Dockerfile`s, `docker-compose.yml`, `infra/caddy/`, `infra/grafana/` |
| Ops | new `docs/runbooks/`, `docs/adr/`, `CHANGELOG.md`, `.env.example` |
| Docs | `docs/IMPLEMENTATION_PLAN.md`, `docs/methodology.md`, `docs/model-cards/**`, `docs/partners/**`, `scripts/verify_plan.py` |

---

## Appendix E — Change log of this plan

| Date | Change |
|---|---|
| 2026-12-07 | v1.0 — initial plan, logo integration, 80 tasks |
| 2026-12-07 | v1.1 — renderer tier, access track, partnership kit, code/Jawan sequence |
| 2026-12-07 | v1.2 — gap audit: timezone and release calendar, baselines, statistics, job semantics, API conventions, tenancy, threat model, publication/corrections, SLOs, environments, test data, drift, governance, replay, billing; 114 tasks; verifier extended with content checks |

---

