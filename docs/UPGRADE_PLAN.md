# Upgrade Plan — Cinema Review Authenticity Platform → Public Research SaaS

| | |
|---|---|
| **Document** | `docs/UPGRADE_PLAN.md` |
| **Version** | 1.0 |
| **Date** | 2026-12-07 |
| **Status** | Proposal — awaiting scope decisions (Section 17) |
| **Repo** | `crastatelvin/cinema-review-authenticity-platform` |
| **Scope** | Product, architecture, ML/research engine, UI, infrastructure, legal/ethics, delivery plan |

> **Execution companion:** the task-level build plan and living checklist is [`docs/IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md). This document explains strategy; that one tracks delivery.

---

## 0. TL;DR

The current repository is a working prototype that proves the pipeline shape: sources → normalization → signals → aggregate score → API/dashboard/chat. A live run was executed end-to-end (76 reviews from Wikipedia, score 76.8/100), and one out-of-the-box startup failure was reproduced (`selectolax` 1.0 breaking import).

It is **not** a public research platform yet:

- The "fake detector" is a toxicity model, not a deceptive-review classifier.
- Two of five scoring signals are inert in default runs (no timestamps, no ratings from scraped sources).
- No users, tenancy, auth, quotas, provenance, model versioning, or reproducibility.
- No per-review results, no evidence, no flagged-review data — the UI is three bare pages.
- Fresh installs crash; dependencies are unpinned; the image carries a full CUDA stack (3.45 GB).
- CI is green while the application cannot boot.

**Verdict:** keep the domain concepts and stack; rebuild the frontend, data model, auth/tenancy, real-time layer, and ML core. Estimated **10–14 weeks** to a credible public beta (solo + AI pair), **4–5 months** to a production SaaS with publishable research artifacts.

Two specific technology questions were evaluated:

1. **CloakBrowser** — a stealth Chromium for evading bot detection. **Do not use it for production ingestion.** It is legally and ethically incompatible with a public research-integrity product. Acceptable only for authorized QA against your own properties or sources with written permission. Details in §8.4.
2. **Liquid Glass UI** — use it as a **layered accent** (app chrome, modals, hero, AI dock), never as the foundation for data-dense surfaces. Browser support and accessibility require explicit fallbacks. Details in §10.2.

"Support all AI providers" is a separate concern from CloakBrowser; it is addressed by an **AI Gateway** abstraction (§9).

---

## 1. Current State Audit

### 1.1 What works (verified)

| Area | Evidence |
|---|---|
| API boots, `/health` 200, `/metrics` exposed | Live run on Kiri/Compose |
| Celery worker consumes jobs from Redis | Job `queued → running → completed` |
| Analysis pipeline end-to-end | 76 reviews → score 76.81 → persisted |
| Postgres + pgvector schema and migration | 6 tables, `vector 0.8.7` |
| SSE chat endpoint | Streams word-by-word `data:` frames |
| Frontend builds and serves 3 routes | `next build` exit 0, `/`, `/chat`, `/analyze/1` all 200 |
| Docker Compose orchestration | 5 services up |

### 1.2 Defects and blockers

| # | Severity | Finding | Evidence |
|---|---|---|---|
| 1 | **Blocker** | Backend and worker crash on import with `selectolax >= 1.0` (Modest backend removed) | Reproduced: `ImportError` at `backend/app/scrapers/scraped_sources.py:6` |
| 2 | **Research-validity blocker** | "Fake probability" is `martin-ha/toxic-comment-model` — measures toxicity, not deception | `backend/app/ml/fake_detector.py:8` |
| 3 | **Validity** | Burstiness and rating/sentiment signals are always 0 for scraped sources (no `posted_at`, no `rating`) | `scraped_sources.py:52-59`, `analysis_service.py:55-56` |
| 4 | **Validity** | OMDb aggregate ratings are converted into synthetic "reviews" and scored as text | `api_sources.py:61-81` |
| 5 | **Reliability** | One failing source fails the whole job (`asyncio.gather(..., return_exceptions=False)`) | `analysis_service.py:85` |
| 6 | **Reliability** | Blocking `robotparser.read()` runs inside async event loop | `scrapers/base.py:37-46` |
| 7 | **Security** | Single hardcoded key `dev-key`, shipped to the browser; no rotation, scopes, or quotas | `security.py:4`, `frontend/lib/api.ts:2` |
| 8 | **Security** | `/metrics` unauthenticated; rate limiter instantiated but never applied | `main.py:19,35` |
| 9 | **Product** | Chat is deterministic string templates, not an LLM; "streaming" splits words | `agents/chat_agent.py`, `routes/chat.py:22` |
| 10 | **Product** | No per-review output; "Flagged reviews" is a placeholder; chart panel renders empty in captured UI | `FlaggedReviewList.tsx`, `docs/screenshots/analyze-v2.png` |
| 11 | **Research** | No provenance, seeds, model versions, or dataset export → not reproducible | Absent in `db/models.py` |
| 12 | **Ops** | Unpinned deps, `npm install` instead of `npm ci`, 3.45 GB image, Next 14.2.5 CVE | `requirements.txt`, `Dockerfile`, npm warning |
| 13 | **Quality** | Two assertions; CI never imports the app, so it passes while production crashes | `tests/test_aggregator.py`, `.github/workflows/ci.yml` |
| 14 | **Data model** | `Movie.title = query string` (URLs become film titles); no canonical film entity | `analysis_service.py:126` |
| 15 | **Dead code** | `AnalyzeRequest.platforms` ignored; `ReviewPayload`, Redis cache, `fetch_json`, OpenAI/LangChain/Langfuse/Playwright unused | grep-confirmed |
| 16 | **Legal** | Generic scraper bypasses robots for user URLs; usernames stored indefinitely; no retention policy | `scraped_sources.py:67-83` |

### 1.3 Architectural debt

- Sync SQLAlchemy sessions inside async app; no connection pooling strategy.
- No idempotency, cancellation, retries, or per-stage progress.
- Score aggregation is opaque: weights hardcoded, no calibration, no uncertainty.
- Single `AnalysisJob.result` JSON blob; no normalized per-review data exposed.
- No caching: identical queries re-scrape and re-embed everything.
- Embeddings stored but never queried (no near-duplicate search).

---

## 2. Product Strategy

### 2.1 Positioning

**Working name:** *Cinema Review Integrity Observatory* (or "ReelSignal").

A public research platform that measures **review-authenticity risk** across film platforms with transparent methodology, per-review evidence, reproducible datasets, and exportable reports.

**Language rules (non-negotiable for public use):**

- Say **risk index**, **authenticity signals**, **coordination indicators**.
- Never label an individual reviewer as "fake" in public output.
- Every score carries a confidence interval and a methodology link.

### 2.2 Personas and jobs-to-be-done

| Persona | Job |
|---|---|
| Academic researcher | Collect a defensible dataset, run a study, cite methods and version |
| Journalist | Investigate suspicious campaigns, export evidence, publish a report |
| Studio / PR analytics | Monitor a title's review health pre/post release |
| Platform trust & safety | Benchmark detection heuristics on labeled data |
| Film marketer / distributor | Compare platform sentiment and anomaly timing |

### 2.3 Differentiators

1. Per-review explainability with evidence spans (not a black-box number).
2. Coordination and burst detection (temporal + textual + account-level).
3. Provenance and reproducibility manifests on every run.
4. Public benchmark and model cards.
5. Multilingual (English + Hindi/Hinglish at launch).
6. Open methodology, citable datasets.

### 2.4 Success metrics

**Product:** time-to-first-insight < 90 s; run success rate > 98%; p95 API < 400 ms (non-analysis); SSE event latency < 1 s; NPS > 40.

**Research:** benchmark F1/AUC published per language; calibration error (ECE) < 0.05; at least one external study completed end-to-end; dataset DOI issued.

### 2.5 Scope tiers

| Tier | Contents |
|---|---|
| **MVP (beta)** | Auth, orgs, canonical titles, API-first sources, stage-isolated jobs, SSE progress, per-review explorer, calibrated risk score with CI, exports (CSV/PDF), methodology page |
| **v1** | Monitoring/watchlists, comparisons, public report links, datasets + DOI metadata, annotation tool, benchmark leaderboard, AI assistant with tool calls |
| **v2** | Multi-language models, coordination graph, partner APIs, billing, on-prem deployment, research collaborations |

---

## 3. Target Architecture

```text
┌─────────────────────────────────────────────────────────────────────┐
│ Next.js 15 (App Router, TS)                                        │
│  Marketing · Auth · Dashboard · Run (live) · Reviews · Compare     │
│  Datasets · Benchmark · Methodology · Settings · Public reports    │
│  Tailwind + shadcn/ui · TanStack Query · SSE · Liquid Glass accent │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ HTTPS
┌───────────────────────────────▼─────────────────────────────────────┐
│ Caddy / Nginx  (TLS, compression, rate limiting, security headers)  │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│ FastAPI (async)                                                     │
│  OIDC auth · RBAC · org scoping · API keys · quotas · audit log     │
│  REST v1 · OpenAPI · SSE event stream · webhooks                    │
└───────┬───────────────────────┬───────────────────────┬─────────────┘
        │                       │                       │
┌───────▼────────┐   ┌──────────▼─────────┐   ┌─────────▼───────────┐
│ Postgres 16    │   │ Redis 7            │   │ S3 / MinIO / R2     │
│ + pgvector     │   │ queue · streams    │   │ exports · datasets  │
│ RLS-ready      │   │ cache · locks      │   │ model artifacts     │
└────────────────┘   └──────────┬─────────┘   └─────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│ Celery workers (stage-isolated, idempotent, retryable)              │
│  resolve → fetch(source×N) → normalize → dedupe → cluster →         │
│  score → calibrate → aggregate → report                             │
│  Each stage emits events to Redis Streams → SSE                     │
└───────┬───────────────────────────────┬─────────────────────────────┘
        │                               │
┌───────▼──────────────┐        ┌───────▼─────────────────────────────┐
│ Source adapters      │        │ AI Gateway                          │
│ API-first (TMDB,     │        │ OpenAI · Anthropic · Google ·       │
│ OMDb, Reddit, …)     │        │ Mistral · Groq · OpenRouter ·       │
│ + user-supplied URLs │        │ Ollama/vLLM · Azure · Bedrock       │
│ + polite crawler     │        │ BYO keys · routing · cost control   │
└──────────────────────┘        └─────────────────────────────────────┘
        │
┌───────▼─────────────────────────────────────────────────────────────┐
│ Observability: OpenTelemetry · Sentry · Prometheus · Grafana        │
│ Logs: structlog JSON · request IDs · audit trail                    │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.1 Technology choices and rationale

| Concern | Choice | Why |
|---|---|---|
| Frontend | Next.js 15, TypeScript, Tailwind, shadcn/ui, TanStack Query | Server components for marketing/SEO; client components for live data; accessible primitives |
| Charts | visx or ECharts | Composable, accessible, performant for dense data |
| Backend | FastAPI + Pydantic v2, async SQLAlchemy 2 | Typed contracts, OpenAPI, async I/O |
| Jobs | Celery + Redis Streams | Existing familiarity; Streams gives replayable events |
| DB | Postgres 16 + pgvector | Relational integrity + vector search |
| Object storage | S3-compatible (MinIO locally) | Exports, datasets, artifacts |
| Auth | Authlib (OIDC: Google/GitHub) + magic links | No vendor lock-in; self-hostable |
| AI | LiteLLM Proxy or in-house provider adapters | One OpenAI-compatible surface for all providers |
| Inference | ONNX Runtime on CPU; optional GPU worker | Reproducible, cheap, no CUDA in the base image |
| Deploy | Fly.io/Railway for beta; VPS + Compose or K8s later | Speed now, portability later |

### 3.2 Target repo layout

```text
cinema-review/
├── apps/
│   ├── web/                 # Next.js
│   └── api/                 # FastAPI
├── packages/
│   ├── engine/              # signals, scoring, calibration (importable)
│   ├── collectors/          # source adapters + compliance registry
│   └── shared/              # generated API types, design tokens
├── infra/
│   ├── compose/             # dev stack
│   ├── terraform/           # optional
│   └── k8s/                 # optional
├── ml/
│   ├── training/            # fine-tuning, evaluation
│   ├── benchmarks/          # public benchmark definitions
│   └── model_cards/
├── docs/                    # methodology, ADRs, this plan
└── scripts/
```

---

## 4. Data Model v2

### 4.1 Core entities

| Table | Purpose | Key columns |
|---|---|---|
| `organizations` | Tenant | `id, name, slug, plan, created_at` |
| `users` | Identity | `id, email, name, avatar_url, last_login_at` |
| `memberships` | RBAC | `user_id, org_id, role (owner/admin/member/viewer)` |
| `api_keys` | Machine access | `id, org_id, name, prefix, key_hash, scopes[], last_used_at, expires_at` |
| `projects` | Grouping | `id, org_id, name, description` |
| `titles` | Canonical film | `id, tmdb_id, imdb_id, name, year, original_language, metadata jsonb` (+ `title_releases` for per-market dates) |
| `sources` | Collector registry | `id, key, name, kind (api/scrape/user_url), license_status, robots_policy, rate_limit` |
| `runs` | Analysis invocation | `id, project_id, title_id, requested_by, status, config jsonb, seed, code_version, model_version_id, started_at, finished_at, error, stats jsonb` |
| `run_stages` | Per-stage progress | `id, run_id, stage, source_id, status, started_at, finished_at, counts jsonb, error` |
| `run_events` | Replayable event log | `id bigserial, run_id, seq, type, payload jsonb, created_at` |
| `reviews` | Normalized review | `id, run_id, source_id, external_id, platform, author_hash, author_display, language, rating, text, posted_at, fetched_at, source_url, raw_hash, duplicate_of, cluster_id` |
| `review_signals` | Per-signal output | `review_id, signal, value, confidence, evidence jsonb` |
| `clusters` | Near-duplicate groups | `id, run_id, method, size, cohesion, representative_review_id, meta` |
| `embeddings` | Vectors | `review_id, model, vector(384/768)` |
| `platform_reports` | Per-platform result | `run_id, platform, risk_index, ci_low, ci_high, review_count, breakdown jsonb` |
| `flags` | Review-level findings | `review_id, severity, reasons jsonb` |
| `reports` | Shareable output | `id, run_id, token, visibility, expires_at, snapshot jsonb` |
| `datasets` | Versioned snapshots | `id, org_id, name, version, doi, manifest jsonb` |
| `dataset_items` | Membership | `dataset_id, review_id` |
| `annotations` | Ground truth | `review_id, annotator_id, label, confidence, notes` |
| `model_versions` | Registry | `id, name, task, artifact_uri, metrics jsonb, card_md, created_at` |
| `benchmarks` | Public leaderboard | `id, model_version_id, dataset_id, metrics jsonb` |
| `watchlists` / `monitors` | Scheduled runs | `id, org_id, title_id, cadence, channels, last_run_id` |
| `ai_providers` | BYO LLM config | `id, org_id, provider, encrypted_key, base_url, models jsonb, enabled` |
| `prompts` | Versioned prompts | `id, key, version, template, meta` |
| `audit_log` | Compliance | `org_id, actor_id, action, target, meta, ip, created_at` |
| `usage_events` | Metering | `org_id, kind, quantity, meta, created_at` |

### 4.2 Constraints and indexes

- Unique: `(run_id, source_id, external_id)`, `(org_id, slug)`, `(dataset_id, review_id)`.
- Indexes: `reviews(run_id)`, `reviews(cluster_id)`, `run_events(run_id, seq)`, `embeddings` HNSW on cosine.
- Partition `run_events` by month once volume grows.
- Enforce org scoping in the repository layer (and optionally Postgres RLS).
- Soft delete via `deleted_at` on user-facing entities; hard delete for erasure requests.

### 4.3 Reproducibility manifest (attached to every run)

```json
{
  "run_id": "…",
  "code_version": "git:abc1234",
  "model_versions": {"classifier": "v1.2.0", "embeddings": "paraphrase-multilingual-MiniLM-L12-v2"},
  "config_hash": "sha256:…",
  "seed": 42,
  "sources": [{"key": "tmdb", "version": "2026-12-01", "license": "api"}],
  "created_at": "…"
}
```

---

## 5. API Design

### 5.1 Principles

- REST + JSON, `/api/v1`, OpenAPI generated from Pydantic.
- RFC 7807 `application/problem+json` errors.
- Cursor pagination (`?cursor=&limit=`), never offsets for large tables.
- `Idempotency-Key` required on `POST /runs`.
- ETags for cached reads; `Retry-After` on 429.
- All writes audited.

### 5.2 Endpoints (v1)

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/login` · `/auth/callback` · `/auth/logout` | OIDC / magic link |
| GET | `/auth/me` | Current user + orgs |
| GET/POST | `/orgs` · `/orgs/{id}/members` · `/orgs/{id}/api-keys` | Tenancy |
| CRUD | `/projects` | Projects |
| GET | `/titles/search?q=` | Canonical film lookup |
| POST | `/runs` | Create analysis (idempotent) |
| GET | `/runs?status=&project=` | List |
| GET | `/runs/{id}` | Summary + stage statuses |
| GET | `/runs/{id}/events` | **SSE** live progress, resumable |
| POST | `/runs/{id}/cancel` | Cancel |
| GET | `/runs/{id}/reviews?platform=&min_risk=&q=` | Explorer |
| GET | `/runs/{id}/reviews/{rid}` | Detail + evidence |
| GET | `/runs/{id}/export?format=csv\|parquet\|pdf` | Export |
| POST | `/comparisons` | Multi-run/platform diff |
| CRUD | `/monitors` | Watchlists + schedules |
| POST | `/reports` · GET `/r/{token}` | Shareable report |
| CRUD | `/datasets` · POST `/datasets/{id}/export` | Research data |
| GET | `/benchmarks` · `/models` | Public leaderboard |
| POST | `/chat/stream` | SSE AI assistant with tools |
| GET/POST | `/settings/ai-providers` | BYO LLM keys |
| GET | `/audit-log` | Admin |

### 5.3 Rate limits and quotas

- Per API key: 60 req/min default; burst 120.
- Concurrent runs: tier-based (free 1, research 3, pro 20).
- Analysis cost model: reviews processed + sources fetched.
- Redis token bucket; headers `X-RateLimit-*`.

---

## 6. Real-Time Engine

### 6.1 Stages

`resolve_title → fetch(source×N) → normalize → dedupe → cluster → score → calibrate → aggregate → compose_report`

Each stage and each source emits events. Sources run isolated: individual timeout, retry with jitter, circuit breaker, and skip-on-failure with a recorded reason.

### 6.2 Event transport

**Redis Streams**, not pub/sub, because streams are replayable:

```text
XADD run:{id}:events * type=stage payload={...}
XTRIM run:{id}:events MAXLEN ~ 10000
```

SSE endpoint:

```http
GET /api/v1/runs/{id}/events
Accept: text/event-stream
Last-Event-ID: 42
```

```text
event: stage
id: 43
data: {"stage":"fetch","source":"imdb","status":"completed","count":84,"elapsed_ms":1820}

event: review
id: 44
data: {"review_id":"…","platform":"imdb","risk":0.72}

event: run.completed
id: 45
data: {"risk_index":62.4,"ci":[58.1,66.7]}
```

Heartbeat every 15 s. On reconnect, replay from `Last-Event-ID`. Terminal events close the stream.

### 6.3 Frontend behavior

- Stage timeline with per-source chips (pending/running/done/failed/skipped).
- Partial results stream in: platform cards and review rows appear as data arrives.
- Optimistic skeletons; no full-page spinner.
- Cancellation button; error panel with retry.
- AI dock streams tokens; tool calls render as structured cards (not raw JSON).

### 6.4 Backpressure and fairness

- One worker pool for interactive runs, one for batch/monitors.
- Per-org concurrency semaphore.
- Large runs chunked by source; partial scores available before completion.

---

## 7. Research / ML Engine v2

### 7.1 Signals

| Signal | Method | Notes |
|---|---|---|
| Deceptive-review probability | Fine-tuned transformer (DistilBERT/DeBERTa; MuRIL/IndicBERT for Hindi) | Replaces the toxicity proxy |
| Near-duplicate clusters | MinHash LSH + embedding cosine (pgvector) | Cluster size, cohesion |
| Template/phrase reuse | n-gram frequency + embedding prototypes | Evidence spans |
| Temporal coordination | Inter-arrival KS test vs Poisson, burst z-score, synchronized rating windows | Requires real timestamps |
| Rating–text consistency | ABSA / sentiment model vs normalized rating | Per-review residual |
| Reviewer coordination | Shared phrasing, co-bursting, account-age signals | Aggregate only; privacy-preserving |
| Platform anomaly | Rating distribution skew vs baseline, language mix | Platform-level |
| Source reliability | Completeness, timestamp coverage, rating coverage | Quality weight, not fake signal |

### 7.2 Scoring and calibration

- Per-signal calibration (isotonic/Platt) on a held-out labeled set.
- Learn aggregation weights (logistic regression or gradient boosting) instead of hand-tuned constants; keep a transparent linear baseline for explainability.
- Output: **risk index 0–100**, 95% CI via bootstrap, per-platform and per-review.
- Separate **evidence confidence** from **risk**; never present a point estimate alone.

### 7.3 Explainability

- Per-signal contribution (SHAP or additive decomposition).
- Top evidence snippets per flagged review.
- Cluster visualization (representative text + members).
- "Why this score" panel with plain-language explanation.

### 7.4 Evaluation protocol

- Datasets: Deceptive Opinion Spam, YelpChi, Amazon fake reviews, plus a film-domain labeled set (annotation tool included).
- Splits: train/valid/test, temporal split where possible.
- Metrics: precision, recall, F1, AUC, PR-AUC, calibration (ECE/Brier), per-language, per-platform.
- Robustness: paraphrase attacks, translation, length shifts.
- Public benchmark page with reproducible configs and model cards.

### 7.5 Model registry and reproducibility

- Artifacts in S3 with SHA-256; ONNX for serving.
- Model card per version: data, metrics, limitations, intended use.
- Every run pins model versions and config hash.
- Rollback by version pin; canary deployments for model updates.

### 7.6 Ethics and limitations

- Risk framing, not accusation.
- Aggregate-first UI; individual reviewers pseudonymized.
- Document false positives and base rates.
- Human-in-the-loop for any public claim.
- IRB/ethics review before human-subjects annotation.

---

## 8. Source Acquisition and Data Strategy

### 8.1 Source tiers

| Tier | Examples | Policy |
|---|---|---|
| **A — Official APIs** | TMDB, OMDb, Reddit, YouTube Data | Default; keys required; cached |
| **B — Licensed/partner** | Platform data partnerships, academic datasets | Contractual |
| **C — User-supplied URLs** | A reviewer pastes a public page | Explicit consent; per-request; robots-aware |
| **D — Polite crawling** | Public pages that permit automated access | Only with documented robots/ToS compliance, rate limits, identification |
| **E — Stealth/evasion** | CloakBrowser-style tooling | **Prohibited for ingestion** (see §8.4) |

### 8.2 Per-source compliance registry

Each source record carries: `license_status`, `robots_policy`, `tos_url`, `rate_limit`, `allowed_paths`, `contact`, `reviewed_by`, `reviewed_at`. A source cannot be enabled without a compliance record.

### 8.3 Normalization and provenance

- Preserve raw payload hash + fetched timestamp + URL.
- Language detection with confidence; store model version.
- Timestamp parsing with timezone normalization; null if unknown (and record coverage).
- Deduplicate exact and near-duplicate text.
- Never synthesize reviews from aggregate ratings (fix OMDb behavior).

### 8.4 CloakBrowser evaluation (requested)

**What it is:** a stealth Chromium binary with 108 C++-level fingerprint patches, distributed as a drop-in Playwright/Puppeteer replacement (`pip install cloakbrowser`, `npm install cloakbrowser`). It targets anti-bot systems (Cloudflare Turnstile, reCAPTCHA v3, FingerprintJS, TLS fingerprinting), offers `humanize=True` behavioral mimicry, proxy/geoip alignment, and persistent profiles. 35.6k GitHub stars, MIT wrapper, proprietary binary, license key required (free: one concurrent session; Pro: scale).

**What it is not:** an AI provider integration. Its "integrations" are browser-automation frameworks (browser-use, Crawl4AI, Crawlee, Scrapling, Stagehand, LangChain, Selenium). "Support all AI providers" is unrelated and handled by the AI Gateway (§9).

**Why it is wrong for this product:**

1. **Legal:** deliberately evading bot detection and CAPTCHA on third-party platforms is likely a ToS violation and, depending on jurisdiction, an unauthorized-access risk. A public research product cannot ship that as its default collection path.
2. **Ethical/credibility:** the product's thesis is review integrity. Using stealth evasion undermines the methodology and invites hostile review.
3. **Reproducibility:** randomized fingerprints, proxies, and detection-dependent behavior make collection non-reproducible — fatal for published research.
4. **Operational:** detection arms race, IP reputation damage, account bans, per-session licensing costs, and a proprietary auto-downloaded binary in the supply chain.
5. **Licensing:** proprietary binary terms and concurrency limits complicate redistribution and open-source claims.

**Where it is acceptable:** authorized QA of your own properties; sources where you have written permission; security research with explicit authorization. If ever used, isolate it in a separate collector service, feature-flag it off by default, allowlist domains, and log every fetch.

**Recommendation: do not adopt.** Build Tier A/B/C collection instead. If a specific source is essential and blocks automation, pursue a partnership or a licensed dataset.

**Rendering is a separate question.** An HTTP-only client cannot see pages that require JavaScript or that sit behind an interstitial — measured directly: BookMyShow, Koimoi and IMDb all refuse plain HTTP (403 challenge / 202 empty). A headless browser is the correct fix for that, and it does not require stealth patches. Use Playwright with a real UA in an isolated renderer service, extract embedded JSON (`__NEXT_DATA__`, JSON-LD, XHR payloads), rate-limit per domain, and store the rendered snapshot hash. Stealth/evasion is only needed once a site has actively challenged the browser — and that is the step to avoid, not the rendering itself.

### 8.5 "They block us — can't we just force it?" (reality check)

**The premise is correct.** Cloudflare, Akamai, DataDome, HUMAN, Kasada and AWS WAF front a large share of review sites. IMDb, Rotten Tomatoes, Metacritic, Letterboxd, Douban and most ticketing platforms actively block automated access. Any plan that assumes otherwise is fiction.

**The conclusion — "overtake them and force the data out" — is wrong for this product.** Not on principle: on yield, cost, and validity. Ranked by how badly each one bites:

| # | Failure mode | What actually happens |
|---|---|---|
| 1 | **Sampling bias (fatal for research)** | The platforms that block hardest are exactly the ones that matter (IMDb, RT, Letterboxd, Douban). What remains scrapeable is the long tail. A corpus assembled from whatever is unprotected cannot answer "is this film's review ecosystem manipulated" — it answers "is the unprotected long tail manipulated." The finding does not generalize, and reviewers will say so. |
| 2 | **Arms race economics** | Residential proxies run $3–8/GB and $15–30/IP/month; CAPTCHA solving $1–3 per 1,000; mobile proxies several times more. Detection updates weekly and is behavioral + TLS (JA3/JA4) + IP reputation + account graph, not just User-Agent. A solo operator maintains this forever and still loses ground. |
| 3 | **Yield collapse** | Blocks arrive as 403/429, silent truncation, shadow-banned content, and partial pages. You cannot tell a complete corpus from a filtered one — the worst possible property for a measurement product. |
| 4 | **Non-reproducibility** | Rotating proxies, randomized fingerprints and detection-dependent rendering mean nobody — including you six months later — can reproduce the collection. Published research built on that is retractable. |
| 5 | **Discovery risk** | Public claims about named films invite defamation review, and opposing counsel subpoenas collection logs. Evasion logs are exhibit A. A clean provenance record is your defence. |
| 6 | **Permanent exclusion** | Platforms blacklist the operator, not the request. The same data is frequently available by asking, licensing, or joining a research program — once. |

**Legal position, stated accurately rather than alarmingly:**

- **US:** the CFAA has been narrowed for logged-out public scraping — *hiQ v. LinkedIn* (9th Cir. 2022) and *Meta v. Bright Data* (N.D. Cal. 2024) rejected CFAA and contract theories for public, unauthenticated access. That is real latitude. It does **not** cover logged-in scraping, defeating technical access controls, ignoring a cease-and-desist, or breaching a negotiated contract. Review text is also copyrighted by its author, and state unfair-competition/trespass claims remain available.
- **EU / UK:** the sui generis database right applies to substantial extractions; ToS is enforceable as contract; usernames are personal data under GDPR; the UK Computer Misuse Act can criminalize circumvention of access controls.
- **India:** DPDP Act 2023 for personal data; IT Act s.66 for unauthorized access.

**Operating rule:** automated access to public, logged-out content at polite rates is a defensible default. Circumventing an explicit block is a different act with a different risk profile — and it is the act that converts a research project into a defendant.

**The strategic point:** coverage is the goal; evasion is one very expensive way to pursue it that also corrupts the sample. §8.6–8.8 get more usable data than an evasion layer would, for less money and with a dataset you can defend.

### 8.6 Escalation ladder — what to do when a source blocks

Run in order; stop at the first rung that meets the coverage requirement. Record which rung each source ended on — that record is part of the methodology.

| Rung | Action | Typical effort | Notes |
|---|---|---|---|
| 0 | **Reuse before fetch** | Hours | Cache, delta fetch, dedupe. Most "we need to scrape this" is re-fetching what you already have. |
| 1 | **Official API** | Days | TMDB `/reviews`, Reddit, YouTube Data, Trakt, AniList, Jikan. Free or cheap; stable schema; legitimate. |
| 2 | **Bulk / public dataset** | Hours–days | IMDb official datasets, IMDb 50k, RT corpus, academic fake-review corpora. Zero legal friction; historical coverage. |
| 3 | **Partnership / license** | Weeks | Platform research programme, academic data agreement, licensed data vendor. Highest yield per unit effort once signed. |
| 4 | **Permitted crawling** | Days | robots-allowed, logged-out, identified UA, per-domain rate limits. §8.8. |
| 5 | **User-supplied URL** | Instant | One page at a time, explicit consent, robots-aware, never bulk-expanded. |
| 6 | **Coverage gap** | — | Record it. Show "source not covered" in the UI with the reason. Never substitute a proxy source silently. |

### 8.7 Source coverage matrix

What is actually obtainable, and how. "Review text" means genuine per-review prose suitable for signal extraction.

| Source | Review text | Access path | Legitimacy | Notes |
|---|---|---|---|---|
| **TMDB** | Yes (limited) | Official API, free key | High | `/movie/{id}/reviews`; metadata + canonical IDs. Already wired in the repo. |
| **OMDb** | No | Official API | High | Ratings/metadata only — **stop synthesising reviews from aggregate scores** (defect #4). |
| **Reddit** | Yes | Official API | High | Threads and comments; strong coordination/brigading signal. Paid tiers since 2023; low-volume research still viable. |
| **YouTube Data** | Yes | Official API | High | Trailer comments; quota-limited (10k units/day default). |
| **Trakt** | Yes | Official API (OAuth) | High | Comments + ratings; film/TV focus. |
| **AniList** | Yes | Public GraphQL | High | Reviews + likes; anime vertical. |
| **MyAnimeList (Jikan)** | Yes | Public API (unofficial mirror of public data) | Medium | Rate-limit hard; treat as best-effort. |
| **IMDb** | No (bulk), Yes (50k corpus) | Official datasets + IMDb 50k | High | Public API discontinued 2018; datasets carry ratings/metadata, not review text; ToS bars scraping. License or use the 50k research corpus. |
| **Rotten Tomatoes** | Historical only | RT corpus (Pang & Lee) | High (historical) | Public API retired; current text requires a licence. |
| **Letterboxd** | No official path | RSS + public pages (ToS-restricted) | Low–medium | Ask for a partnership; do not build the product on it. |
| **Metacritic** | No | — | — | Heavily protected, no API. Exclude. |
| **Douban** | No | — | — | API closed since 2019. Exclude or license. |
| **Deceptive Opinion Spam (Ott 2011)** | Yes | Public research corpus | High | 1,600 hotel reviews, 400 deceptive — gold-standard labels. |
| **YelpCHI (Rayana & Akoglu)** | Yes | Public research corpus | High | ~67k reviews with filtered labels — canonical fake-review benchmark. |
| **Yelp Open Dataset** | Yes | Public download | High | ~699k reviews; training only, not film. |
| **Amazon Reviews (McAuley)** | Yes | Public download | High | 233M reviews; training only. |
| **Common Crawl** | Incidental | Public crawl | High (access) | Filter for review pages; site ToS still governs use of the content. |
| **Wayback Machine** | Historical | Public, rate-limited | High | Longitudinal snapshots; good for "what did this page say in March". |

The practical consequence: **a defensible film-review corpus is assemblable today** from TMDB + Reddit + YouTube + Trakt/AniList + the research corpora, with licensed or partnership access for the blocked majors. That is a real dataset with real coverage — and every row of it is citable.

### 8.8 Building the permitted collector (maximum yield, no evasion)

The collector that replaces an evasion layer:

- **Discover:** sitemaps, RSS/Atom, `schema.org/Review` JSON-LD, public endpoints. Prefer structured data over HTML every time.
- **Fetch:** per-domain token bucket plus a global semaphore; `ETag`/`If-Modified-Since`; gzip/brotli; explicit timeouts; jittered retries; honour `Retry-After`; per-domain circuit breaker that opens on 403/429.
- **Identify:** real UA string with product name and a contact URL; a `/bot` page explaining purpose and opt-out.
- **Parse:** JSON-LD first, then semantic HTML, then versioned selectors with fixture tests. Parser version is stored with every row.
- **Store:** raw payload hash, `fetched_at`, final URL, HTTP status, parser version — the provenance record that makes the corpus defensible.
- **Observe:** yield per source, block rate, freshness, coverage percentage. Surface coverage in the product UI.
- **Hard limits (encoded, not aspirational):** no IP rotation to defeat a block, no CAPTCHA solving, no fingerprint spoofing against third-party sites, no authenticated scraping, no expansion of a user-supplied URL into a bulk crawl.

This collector is also cheaper to run than an evasion stack, and it produces the one thing an evasion stack cannot: a number you can publish.

### 8.9 Release time, and why one date is wrong in India

The signal engine is release-window based, which makes the calendar a first-class data problem rather than a metadata field.

- A film has **many releases**: language versions, staggered regional rollout, overseas-first dates, OTT, and re-releases. Store them in `title_releases`, not as one `release_date` on the title.
- Pre-release signalling only fires when a review precedes **every** release in that market. Otherwise an overseas advance screening reads as fraud.
- OTT and re-release waves are segmented out of the temporal signal; a legitimate second wave must not look like a burst.
- All instants are `timestamptz` in UTC; windows are computed in `Asia/Kolkata`. The current code uses naive `DateTime` + `utcnow()`, which shifts every IST timestamp by 5.5 hours.
- Relative timestamps ("2 days ago") are buckets, and burst statistics refuse `approximate` rows.

Implementation: `IMPLEMENTATION_PLAN.md` §8.1 and P1-34.

### 8.10 Publication posture

Because the output attaches a risk number to a named film, the strategy document has to state the non-technical contract as well:

- Aggregate-first; evidence snippets under 25 words; never name an individual as fake.
- Coverage printed beside every score; a score without coverage is not publishable.
- A corrections and right-of-reply workflow with an SLA, and reports that are versioned rather than edited.
- Legal review before the first public report, in the jurisdiction of publication.

Implementation: `IMPLEMENTATION_PLAN.md` §14.2, P3-14, P3-15.

---

## 9. AI Layer — "Support All AI Providers"

CloakBrowser does not provide provider support; this is a separate subsystem.

### 9.1 Gateway design

Use **LiteLLM Proxy** (OpenAI-compatible) or a thin in-house adapter layer. One internal interface:

```python
class LLMProvider(Protocol):
    async def stream(self, model: str, messages: list[Message], tools: list[Tool] | None) -> AsyncIterator[Event]: ...
    async def embed(self, model: str, texts: list[str]) -> list[list[float]]: ...
```

### 9.2 Supported providers

OpenAI, Azure OpenAI, Anthropic, Google Gemini/Vertex, Mistral, Groq, Together, Fireworks, OpenRouter, Bedrock, Ollama, vLLM, llama.cpp. BYO keys per organization, encrypted at rest (KMS/Fernet), masked in UI, "test connection" action.

### 9.3 Routing, cost, and reliability

- Task→model policy (e.g., cheap model for summaries, strong model for chat).
- Fallback chain with timeouts and retries.
- Per-org monthly token budget and per-run cost cap.
- Response caching for identical prompts.
- Full telemetry: provider, model, tokens, latency, cost, errors.

### 9.4 Tools and RAG

- Tool schema shared across providers (OpenAI function-calling shape; adapters translate).
- Tools: `get_run_summary`, `get_platform_breakdown`, `search_reviews`, `top_flagged_reviews`, `compare_runs`, `explain_signal`.
- Retrieval over run data with citations to review IDs; never invent numbers.
- Prompt registry with versions and an evaluation set.

### 9.5 Guardrails

- Treat review text as untrusted input (prompt-injection defense).
- Redact PII before external calls; per-org policy to disable external providers.
- Output schema validation; no free-form numbers in reports.
- Local-model mode for reproducible/offline research.

---

## 10. Frontend and Design System

### 10.1 Information architecture

```text
/                         Marketing landing (public stats, methodology, CTA)
/login                    OIDC + magic link
/app                      Dashboard (recent runs, watchlist, trends)
/app/new                  Analysis wizard (title → sources → depth)
/app/runs/[id]            Live run: timeline, score, platforms, explorer
/app/runs/[id]/reviews    Full explorer (virtualized table, filters)
/app/compare              Multi-run comparison
/app/monitors             Watchlists, schedules, alerts
/app/datasets             Snapshots, exports, DOI metadata
/app/benchmark            Public leaderboard + model cards
/app/settings             Org, members, API keys, AI providers, usage
/methodology              Public, versioned
/r/[token]                Public shareable report
```

### 10.2 Liquid Glass evaluation (requested)

**What it is:** Apple's 2025 design language (iOS 26 / macOS Tahoe). On the web it is approximated with `backdrop-filter: blur() saturate()`, layered specular highlights, and an SVG `feDisplacementMap` for real refraction (Chromium). Reference implementations exist (`liquid-glass-react`, MIT, ~6.9k stars; pure-CSS variants).

**Reality check:**

- Refraction works well in Chromium; **Safari and Firefox get blur only** (no displacement).
- Real-time filters are GPU-expensive on large areas and low-end devices.
- Glass reduces text contrast; it fails WCAG AA if used behind body text.
- It is a *visual language*, not a data-visualization system.

**Recommendation: yes, as an accent layer — not the foundation.**

| Use glass | Do not use glass |
|---|---|
| Top bar, sidebar, command palette | Data tables and dense grids |
| Modals, sheets, floating AI dock | Charts and axis labels |
| Hero CTA, onboarding cards | Long-form text and forms |
| Toasts and status pills | Anything requiring precise color reading |

**Implementation spec:**

```css
:root {
  --glass-bg: color-mix(in srgb, var(--surface) 72%, transparent);
  --glass-border: color-mix(in srgb, white 18%, transparent);
  --glass-highlight: color-mix(in srgb, white 28%, transparent);
}

.glass {
  background: var(--glass-bg);
  backdrop-filter: blur(20px) saturate(180%);
  border: 1px solid var(--glass-border);
  box-shadow:
    inset 0 1px 0 var(--glass-highlight),
    0 20px 40px rgb(0 0 0 / 0.25);
  border-radius: 20px;
}

/* Real refraction: Chromium only */
@supports (backdrop-filter: url(#lg-dist)) {
  .glass--refract {
    backdrop-filter: url(#lg-dist) blur(2px) saturate(180%);
  }
}

/* Accessibility and performance fallbacks */
@media (prefers-reduced-transparency: reduce) {
  .glass { background: var(--surface-solid); backdrop-filter: none; }
}
@media (prefers-reduced-motion: reduce) {
  .glass { transition: none; }
}
```

Guardrails:

- Max 2–3 glass surfaces visible at once.
- Solid backing behind text; maintain 4.5:1 contrast.
- Disable refraction when `deviceMemory < 4` or user preference is set.
- No animated filters on scroll; animate transform/opacity only.
- Respect `prefers-reduced-transparency`, `prefers-contrast`, and `prefers-reduced-motion`.

### 10.3 Design tokens

- Typography: Inter/Geist; 14/16/20/24/32/44 scale.
- Spacing: 4-pt base.
- Color: neutral base + one accent + semantic risk ramp (green → amber → red) that is colorblind-safe.
- Elevation: solid cards for content; glass only for chrome.
- Motion: 150–250 ms, ease-out; no gratuitous animation.

### 10.4 Component inventory

App shell, nav, command palette, org switcher, run wizard, stage timeline, score gauge with CI, signal waterfall, platform comparison, review table (server-side pagination/sort/filter, virtualized), evidence drawer, cluster view, empty/loading/error states, toast system, export dialog, share dialog, AI dock, settings forms, API key manager, provider manager.

### 10.5 Accessibility and performance budgets

- WCAG 2.2 AA; keyboard-first; focus visible; screen-reader labels.
- LCP < 2.5 s; INP < 200 ms; CLS < 0.1.
- Initial JS < 200 KB gzip; route-level code splitting.
- Charts have data tables as accessible alternatives.

### 10.6 i18n and SEO

- English + Hindi at launch; ICU messages; RTL-ready structure.
- Marketing and methodology pages statically rendered with metadata, OG images, sitemap.

---

## 11. Security, Privacy, Legal, Research Integrity

### 11.1 Security

- OIDC + magic links; short-lived sessions; CSRF protection.
- RBAC (owner/admin/member/viewer) and org scoping enforced server-side.
- Scoped API keys (hash at rest, prefix display, rotation, revocation).
- Rate limits, quotas, abuse detection.
- Dependency pinning and scanning (`pip-audit`, `npm audit`, Trivy, Semgrep).
- Secrets in a manager; never in images or client bundles.
- Signed webhooks; SSRF protection on user-supplied URLs (block private ranges, DNS rebinding).
- Audit log for sensitive actions.
- Backups + restore drills; documented RPO/RTO.

### 11.2 Privacy

- Hash reviewer identifiers; display pseudonyms only where necessary.
- Configurable retention (default 90 days for raw text; aggregates longer).
- GDPR/DPDP erasure workflow.
- Data processing agreement and subprocessor list.
- No external LLM calls with review text unless the org opts in.

### 11.3 Legal

- Per-source compliance registry (§8.2); legal review before public launch.
- Terms of service, privacy policy, acceptable use, disclaimer.
- Clear "risk signal, not proof" language.
- No public accusations against named individuals.
- Trademark care: "Liquid Glass" is Apple's design language; describe your style, don't imply affiliation.

### 11.4 Research integrity

- Public methodology page with version history.
- Model cards and benchmark results.
- Limitations and false-positive disclosure.
- Reproducibility manifest on every run.
- Ethics review before annotation studies.

---

## 12. Infrastructure and DevOps

### 12.1 Images

- Multi-stage builds; `uv` with lockfile for Python; `npm ci` for Node.
- CPU-only torch or ONNX runtime; no CUDA in the API image.
- Target: API < 800 MB, worker < 1.2 GB, web < 300 MB.
- Non-root user; healthchecks; read-only root where possible.

### 12.2 Environments

- `dev` (Compose), `staging`, `prod`.
- Managed Postgres with pgvector; managed Redis; S3-compatible storage.
- Fly.io/Railway for beta; VPS + Compose or K8s when scale demands.

### 12.3 CI/CD

- Lint, typecheck, unit, integration (Testcontainers), contract tests (Schemathesis), e2e (Playwright), a11y (axe), load (k6).
- **CI must boot the app** — import smoke test in every pipeline.
- Build images, scan, sign (cosign), deploy to staging, manual promote to prod.
- Migrations gated and reversible.

### 12.4 Observability

- OpenTelemetry traces across API → worker → DB.
- Sentry for errors; Prometheus metrics; Grafana dashboards.
- Structured JSON logs with request/run IDs.
- Alerts: run failure rate, queue depth, p95 latency, error budget.

---

## 13. Testing and QA Strategy

| Layer | Tooling | Gate |
|---|---|---|
| Unit | pytest, Vitest | 80% on engine and API |
| Integration | Testcontainers (PG, Redis) | Every PR |
| Contract | Schemathesis against OpenAPI | Every PR |
| E2E | Playwright | Critical flows |
| Visual | Storybook + Chromatic (optional) | UI PRs |
| Accessibility | axe-core | Every PR |
| Load | k6 | Pre-release |
| Security | pip-audit, npm audit, Trivy, Semgrep, ZAP | Every PR / weekly |
| ML evaluation | Golden set + benchmark harness | Model changes |

Critical E2E flows: sign up → run analysis → stream progress → explore reviews → export → share report; create API key → call API; monitor → scheduled run → alert.

---

## 14. Delivery Roadmap

### Phase 0 — Stabilize (3–5 days)

- Fix `selectolax` import (lexbor with fallback).
- Pin all dependencies; add lockfiles.
- CI imports the app and runs a boot smoke test.
- Slim images; remove unused deps; fix `npm ci`.
- Correct OMDb pseudo-review behavior; per-source isolation.
- Add `.env` validation and startup checks.

**Exit:** fresh `compose up` boots green; CI catches import failures; image < 1.2 GB.

### Phase 1 — Core platform (2–3 weeks)

- Auth, orgs, memberships, API keys, quotas.
- Schema v2 + migrations; canonical titles.
- Stage-isolated runs with Redis Streams and SSE.
- New app shell, wizard, live run page, review explorer.
- Exports (CSV/PDF).

**Exit:** a real run streams live; every displayed number traces to the DB; auth and quotas enforced.

### Phase 2 — Engine credibility (3–4 weeks)

- Fine-tuned classifier + calibration; multilingual path.
- Near-duplicate clustering; temporal and rating-consistency signals.
- Per-review flags with evidence.
- Evaluation harness, model registry, model cards.
- Methodology page and benchmark.

**Exit:** published metrics on held-out data; calibrated CIs; evidence in UI.

### Phase 3 — Research depth (3–4 weeks)

- Projects, comparisons, monitors/alerts.
- Public report pages; datasets with DOI metadata.
- Annotation tool and inter-annotator agreement.
- AI assistant with tool calls and multi-provider gateway.
- Admin and audit views.

**Exit:** an external researcher completes a study unaided.

### Phase 4 — Hardening and launch (2 weeks)

- Security review, load tests, observability, runbooks.
- Legal pages and compliance review.
- Staging → production; onboarding and docs.
- Launch checklist: SLOs, backups, incident process.

**Exit:** public beta live within SLOs.

**Total:** 10–14 weeks to public beta; 4–5 months to production SaaS with publishing.

---

## 15. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Source access/ToS volatility | Data gaps | API-first, compliance registry, fallbacks, partnerships |
| Labeled data cost | Model quality | Annotation tool, public datasets, active learning |
| Legal exposure of public claims | Existential | Risk language, aggregate-first, legal review, disclaimers |
| Solo bandwidth | Delay | Phase gating, MVP discipline, buy vs build |
| Detection arms race (if scraping) | Instability | Don't build on evasion; use APIs |
| LLM cost/latency | UX/cost | Routing, caching, budgets, local models |
| Model drift | Trust | Versioning, canary, benchmark |
| Glass UI performance | UX | Accent-only, fallbacks, caps |

---

## 16. Cost Model (beta estimate)

| Item | Monthly |
|---|---|
| API + worker (2–4 vCPU, 4–8 GB) | $40–120 |
| Managed Postgres + pgvector | $20–60 |
| Redis | $10–30 |
| Object storage + egress | $5–20 |
| LLM usage (BYO keys) | $20–200 |
| Observability | $0–50 |
| Domain/TLS | ~$2 |
| **Total** | **$100–480** |

Excluded: proxies (avoided), paid datasets, legal review, annotation stipends.

---

## 17. Decisions Required

1. **Hosting:** Fly/Railway (fast) vs VPS + Compose (cheap/controllable)?
2. **Access model:** invite-only research beta (recommended) vs public signups at launch?
3. **Data policy:** confirm the no-evasion rule (§8.5) and pick the collector rungs you want enabled (§8.6) — API-first plus public datasets is the recommended baseline. Which API keys can you provide (TMDB, Reddit, YouTube, Trakt)?
4. **Publishing:** public datasets/DOI and benchmark leaderboard, or private reports only?
5. **Languages:** English + Hindi at launch, or English first?
6. **AI providers:** which BYO providers must be supported day one? Any requirement for fully local/offline mode?
7. **Design:** Liquid Glass as accent (recommended) or full visual direction?

---

## 18. Appendices

### A. Environment variables (target)

```env
ENV=production
APP_BASE_URL=https://…
DATABASE_URL=postgresql+asyncpg://…
REDIS_URL=rediss://…
S3_ENDPOINT=…
S3_BUCKET=…
OIDC_ISSUER=…
OIDC_CLIENT_ID=…
OIDC_CLIENT_SECRET=…
SESSION_SECRET=…
ENCRYPTION_KEY=…
TMDB_API_KEY=
OMDB_API_KEY=
REDDIT_CLIENT_ID=
REDDIT_CLIENT_SECRET=
LLM_DEFAULT_PROVIDER=openai
LLM_DEFAULT_MODEL=gpt-4.1-mini
OTEL_EXPORTER_OTLP_ENDPOINT=…
SENTRY_DSN=…
```

### B. Dependency policy

- Python: `uv` + `uv.lock`; pin exact versions; no CUDA in API/worker images.
- Node: `npm ci` + committed lockfile; Dependabot/Renovate.
- Security scanning in CI; no unmaintained packages.
- Remove unused deps (OpenAI SDK only if used via gateway; Playwright only in a separate collector image).

### C. Glossary

- **Risk index** — calibrated 0–100 score with CI; higher = more anomalous.
- **Signal** — one measurable indicator (duplication, burstiness, classifier probability).
- **Run** — one analysis invocation with pinned config, models, and data sources.
- **Provenance** — where each review came from, when, and under what policy.
- **Manifest** — reproducibility record attached to a run or dataset.

---

*End of document.*
