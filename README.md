<div align="center">

<img src="docs/images/cinema-logo.png" alt="Cineverity — Review Authenticity" width="200"/>

# Cineverity

### Is this film's review buzz real?

**Review-authenticity intelligence for Indian & global cinema — per-review risk, coordination signals, and explainable evidence. Not a verdict: a signal you can audit.**

[![Python](https://img.badges.sh/Python-3.11%2B-E8B64A?style=flat&logo=python&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://www.python.org/)
[![Backend](https://img.badges.sh/Backend-FastAPI-E8B64A?style=flat&logo=fastapi&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://fastapi.tiangolo.com/)
[![Frontend](https://img.badges.sh/Frontend-Next.js_15-E8B64A?style=flat&logo=nextdotjs&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://nextjs.org/)
[![Design](https://img.badges.sh/Design-Meta_Astryx_Gothic-E8B64A?style=flat&logo=lucide%3Asparkles&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://github.com/meta/astryx)
[![Database](https://img.badges.sh/Database-PostgreSQL_%2B_pgvector-E8B64A?style=flat&logo=postgresql&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://github.com/pgvector/pgvector)
[![Queue](https://img.badges.sh/Queue-Celery_%2B_Redis-E8B64A?style=flat&logo=redis&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://redis.io/)
[![Deploy](https://img.badges.sh/Deploy-Docker-E8B64A?style=flat&logo=docker&logoColor=E8B64A&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](https://www.docker.com/)
[![Tests](https://img.badges.sh/Tests-312%2B_Backend-E8B64A?style=flat&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](#-testing)
[![License](https://img.badges.sh/License-MIT-E8B64A?style=flat&labelColor=0A0A0B&font=Space+Grotesk&fontWeight=700)](LICENSE)

<sub>Badges by <a href="https://badges.sh/">badges.sh</a> · Design system: <a href="https://github.com/meta/astryx">Meta Astryx</a> (Gothic luxury theme)</sub>

</div>

---

> Movie marketing manufactures buzz. Cineverity measures whether the review activity around a film looks **organic or coordinated** — duplicate phrasing, template reuse, burst timing, rating–text mismatch, author concentration — and returns an explainable risk score per review, per platform, and overall, always with confidence intervals and coverage disclosure. Blocked sources are shown as gaps, never silently dropped. A score is a prioritisation signal with evidence, never an accusation.

---

## Screenshots

| Home — pitch-black luxury hero, live search | Analysis result — gauge, CI, pipeline stages |
|---|---|
| <img src="./docs/screenshots/home-astryx.png" width="420" alt="Cineverity home — pitch black luxury redesign on Astryx Gothic"/> | <img src="./docs/screenshots/run-astryx.png" width="420" alt="Completed analysis run — coordination risk gauge, per-platform score, pipeline stages"/> |

| Dashboard — run history with status & band badges | Methodology — signals S1–S12, scoring, limitations |
|---|---|
| <img src="./docs/screenshots/dashboard-astryx.png" width="420" alt="Dashboard — run history table with status and band badges"/> | <img src="./docs/screenshots/methodology-astryx.png" width="420" alt="Methodology — review authenticity signals and scoring"/> |

---

## Highlights

| | |
|---|---|
| 🔎 **Name or URL in, evidence out** | Type a film name (candidate picker with poster/year/language) or paste any review-page URL. A key-free Wikipedia fallback resolves names even with zero provider keys configured. |
| 🧬 **12-signal engine** | Deception probability, duplication (exact/embedding/MinHash), template reuse, temporal bursts, rating–text mismatch, distribution anomalies, author concentration, cross-platform divergence, coordination graph… |
| 📊 **Honest uncertainty** | Coverage-aware renormalisation (missing signal ≠ clean), author-cluster bootstrap CIs, `insufficient_coverage` instead of fake point estimates |
| 🌏 **India-first** | BookMyShow/IMDb partnership track, Times of India, Koimoi, Bollywood Hungama, Hinglish/code-mixed handling, EN/हिंदी UI |
| 🔁 **Reproducible runs** | Seeded pipeline, replay, stored reviews/signals — every number traces to evidence spans |
| 🛡️ **Product depth** | Magic-link auth + orgs/RBAC, scoped API keys, plan limits, monitors with alerts, HMAC webhooks with replay, CSV/Parquet/PDF exports, versioned public reports with right-of-reply, versioned datasets, audit log, per-run cost alerts |
| 🎬 **Premium interface** | Complete redesign on **Meta Astryx** (Gothic theme): pitch-black glass, gold accents, animated gauges/bars/count-ups, cursor spotlight, scroll progress, ⌘K command palette |
| 🚀 **Operable** | Prometheus metrics + alerts, structured logs, Sentry-ready tracing, signed images (SBOM + cosign gate), backup/restore drill, load-tested with published SLO report |

---

## How it works

```
Name or URL ──▶ Resolve ──▶ Plan sources ──▶ Collect ──▶ Normalize ──▶ Dedupe/cluster ──▶ Score ──▶ Explain ──▶ Persist
                 TMDB       language/        per-source   language/     MinHash +         per-review  evidence    every number
                 or Wiki    date aware       isolated     script        embeddings        → platform  spans + CI  traceable
                 fallback                   fetches                    (S1…S12)          → overall
```

- **Per-review risk first**, then per-platform, then overall. Divergence between platforms is a *signal*, not a score penalty.
- **The LLM never computes the score.** The optional AI assistant explains stored aggregates through tools (template fallback when no provider is configured).
- **Access is honest:** public/licensed sources only — no authenticated scraping, no CAPTCHA solving. Partnership kit in [`docs/partners/`](docs/partners/).

---

## Architecture

```text
┌──────────────────────────────────────────────────────────────────┐
│  Next.js 15 Frontend  (Meta Astryx Gothic design system)          │
│  Home · Run · Dashboard · Compare · Settings · Chat · Reports     │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP / SSE via server-side proxy (no client secrets)
┌──────────────────────────────▼───────────────────────────────────┐
│  FastAPI Backend  (/api/v1/*)                                     │
│  runs · titles · chat · auth · orgs · keys · monitors · datasets  │
│  reports · webhooks · billing · admin · status · metrics          │
└──────────────────────────────┬───────────────────────────────────┘
                               │ enqueue
                 ┌─────────────▼─────────────┐
                 │  Celery + Redis workers   │
                 └─────────────┬─────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────────┐
│  Analysis pipeline                                                │
│  resolve → plan → fetch (isolated) → normalize → dedupe → score   │
│  → aggregate (bootstrap CI) → explain → persist                   │
└──────────────────────────────┬───────────────────────────────────┘
                               │
                 ┌─────────────▼─────────────┐
                 │  PostgreSQL + pgvector    │
                 └───────────────────────────┘
```

---

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript, **Meta Astryx (Gothic)**, Recharts |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic (20 migrations) |
| Async | Celery (Redis broker), SSE run events |
| Database | PostgreSQL + pgvector |
| ML | Sentence-Transformers embeddings, scikit-learn, calibrated signal models (S1–S12) |
| Sources | TMDB / Reddit / YouTube / OMDb APIs, generic web renderer (http → Playwright → gated vendor), research corpora |
| Observability | Prometheus + Grafana/alert rules, structlog, Sentry-ready |
| DevOps | Docker Compose (+ signed prod overlay), GitHub Actions release (SBOM + cosign) |

---

## Quickstart

```bash
git clone https://github.com/crastatelvin/cinema-review-authenticity-platform.git
cd cinema-review-authenticity-platform
cp .env.example .env            # optional: fill keys you have — none required to start
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

- Frontend: http://localhost:3000
- Backend: http://localhost:8000 · health: `/health` · OpenAPI: `/docs`

> **No keys? Still works.** With zero provider keys, name search resolves through the Wikipedia fallback and URL inputs collect via the generic web source (`ENABLE_SCRAPED_SOURCES=true`). Add `TMDB_API_KEY` / `REDDIT_*` / `YOUTUBE_API_KEY` for richer multi-platform data.
>
> Secrets live only in `.env` (server-side). The browser talks exclusively to the Next.js proxy — no `NEXT_PUBLIC_*` secrets, ever.

---

## Usage

```bash
# 1) Analyze by name or URL (v1 API)
curl -X POST http://localhost:8000/api/v1/runs \
  -H "x-api-key: dev-key" -H "Content-Type: application/json" \
  -d '{"query":"Jawan"}'

# 2) Resolve first when a name is ambiguous
curl -X POST http://localhost:8000/api/v1/titles/resolve \
  -H "x-api-key: dev-key" -H "Content-Type: application/json" -d '{"input":"Animal"}'

# 3) Poll / stream the run, then read evidence
curl http://localhost:8000/api/v1/runs/<run_id> -H "x-api-key: dev-key"
curl "http://localhost:8000/api/v1/runs/<run_id>/reviews?limit=25" -H "x-api-key: dev-key"

# 4) Compare runs, export evidence
curl -X POST http://localhost:8000/api/v1/comparisons \
  -H "x-api-key: dev-key" -H "Content-Type: application/json" -d '{"run_ids":[1,2]}'
curl "http://localhost:8000/api/v1/runs/<run_id>/export?format=csv" -H "x-api-key: dev-key" -o reviews.csv
```

## API reference (highlights)

| Area | Endpoints |
|---|---|
| Runs | `POST /api/v1/runs` · `GET /api/v1/runs` · `GET /{id}` · `GET /{id}/reviews` · `GET /{id}/events` (SSE) · `POST /{id}/replay` · `GET /{id}/export` (csv/parquet/pdf) |
| Titles | `POST /api/v1/titles/resolve` · `POST /api/v1/titles/plan` |
| Compare | `POST /api/v1/comparisons` |
| Chat | `POST /api/v1/chat` · `POST /api/v1/chat/stream` (SSE AI explanations) |
| Auth & orgs | magic-link `POST /auth/magic-link` + `/auth/verify` + `/auth/me` · `/orgs` CRUD/memberships · scoped `/api-keys` |
| Product | `/monitors` (scheduled re-runs + alerts) · `/webhooks` (HMAC-signed, retries/replay) · `/datasets` (versioned snapshots) · public reports + corrections · `/billing` (plan limits, usage) · `/admin/audit` · `/admin/costs` · `/events` funnel |
| Ops | `GET /health` · `GET /api/v1/status` · `GET /metrics` (authenticated) |

---

## Configuration (essentials)

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@db:5432/cinema_review
REDIS_URL=redis://redis:6379/0
ENABLE_SCRAPED_SOURCES=true
TMDB_API_KEY=            # optional — Wikipedia fallback covers name search
REDDIT_CLIENT_ID=        # optional
YOUTUBE_API_KEY=         # optional
AI_PROVIDERS_JSON=       # optional OpenAI-compatible providers for chat
DATA_RESIDENCY_REGION=   # DPDP pin per deployment (ADR 0001)
```

Full annotated list: [`.env.example`](.env.example) (parity-enforced against backend settings). Production booting refuses placeholder secrets and the default legacy key (see [`docs/security-review.md`](docs/security-review.md)).

---

## Testing & verification

```bash
# Backend (312+ tests against a real migrated Postgres)
cd backend && python -m pytest

# Frontend
cd frontend && npm test && npm run build

# Plan/doc consistency (114 tracked tasks, links, references)
python3 scripts/verify_plan.py
```

Measured: 50-concurrent load test with published SLO report ([`docs/load-test-report.md`](docs/load-test-report.md)); backup/restore drill ([`docs/backup-restore.md`](docs/backup-restore.md)).

---

## Documentation

| Document | What it covers |
|---|---|
| [`docs/onboarding.md`](docs/onboarding.md) | Quickstart + researcher walkthrough + FAQ |
| [`docs/design-system.md`](docs/design-system.md) | Astryx Gothic luxury design system, tokens, motion |
| [`docs/methodology.md`](docs/methodology.md) | Signals S1–S12, scoring, calibration, coverage, limitations |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | The build: 114 tracked tasks with acceptance criteria (110 done; 4 external gates remain) |
| [`docs/UPGRADE_PLAN.md`](docs/UPGRADE_PLAN.md) | Strategy, architecture, source-access research |
| [`docs/partners/`](docs/partners/) | Access matrix, methodology one-pager, data terms, outreach log |
| [`docs/security-review.md`](docs/security-review.md) · [`docs/compliance-review.md`](docs/compliance-review.md) | Security audit (SSRF/auth/secrets) · per-source compliance |
| [`docs/observability.md`](docs/observability.md) · [`docs/runbooks.md`](docs/runbooks.md) · [`docs/deploy.md`](docs/deploy.md) | Dashboards/alerts · on-call runbooks · signed deploy procedure |

---

## Security & legal notes

- Respect each source platform's Terms of Service; sources are enabled only where access is public-and-permitted or licensed. Blocked/partner-gated sources are disclosed as coverage gaps — never bypassed (no authenticated scraping, no CAPTCHA solving).
- SSRF-guarded fetching, scoped+quota'd API keys, org RBAC, audit logging, HMAC webhooks — see [`docs/security-review.md`](docs/security-review.md).
- Scores are risk signals with confidence intervals, not verdicts about individual reviewers. Cite with CI + coverage (Methodology v1.0).
- Never commit secrets. Production refuses placeholder credentials at boot.

---

## License

MIT — see [LICENSE](LICENSE). Frontend design system: [Meta Astryx](https://github.com/meta/astryx) (MIT). Badges: [badges.sh](https://badges.sh/).

<div align="center"><sub>◆ Evidence over accusations ◆</sub></div>
