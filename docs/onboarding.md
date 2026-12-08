# Onboarding — Cineverity (P4-07)

For operators running the stack and researchers using it. Methodology:
`docs/methodology.md`; legal: `/legal/terms`, `/legal/privacy`, `/legal/dpa`.

## Run it locally (5 minutes)

```bash
cp .env.example .env   # fill keys you have; empty keys disable those sources
docker compose up --build -d
docker compose exec backend alembic upgrade head
# frontend: http://localhost:3000   backend: http://localhost:8000/health
```

Without TMDB/Reddit keys the title resolver still accepts review-page URLs
and the generic web source works; coverage reflects what was reachable.

## Researcher walkthrough (the unaided first study)

1. **Start a run** — home page or `/app/new`: type a film name (e.g.
   *Jawan*) or paste a review-page URL. If the name is ambiguous, pick
   from the candidate cards (poster, year, language, match %). The wizard
   shows the source plan preview before launching.
2. **Watch progress** — the run page streams stage events (fetch per
   source, dedupe, score). Blocked sources appear as coverage states,
   never silently missing.
3. **Read the result** — overall risk always comes with a bootstrap CI,
   a band, and a coverage status. `insufficient_coverage` means: do not
   quote a point score. Per-platform cards show divergence; divergence is
   a signal, not a penalty.
4. **Audit evidence** — open any review to see its signals (S1–S12),
   reasons, and evidence spans. Every number traces to stored reviews.
5. **Compare** — `/app/compare?runs=<id1>,<id2>` renders multi-run diffs
   with CIs and delta-vs-first.
6. **Export / publish** — run page exports CSV/Parquet/PDF; create a
   public report snapshot (aggregate-only, versioned, expirable,
   revocable) with a right-of-reply form for studios/platforms.
7. **Reproduce** — the same input + seed replays the pipeline; model and
   weights versions are recorded on the run.

## API quickstart

```bash
# magic-link session (dev returns dev_token; production emails the link)
curl -X POST localhost:8000/api/v1/auth/magic-link -d '{"email":"you@example.com"}' -H 'Content-Type: application/json'
curl -X POST localhost:8000/api/v1/runs -H 'Content-Type: application/json' \
  -d '{"query":"Jawan"}'   # or a review-page URL; add selected_tmdb_id after /titles/resolve
curl localhost:8000/api/v1/runs/<id>   # poll or use run events SSE
```

API keys (scoped, quota-metered) are managed under `/app/settings`;
plan limits return `429 PLAN_LIMIT_EXCEEDED`.

## FAQ

**Why is coverage partial / a source missing?**
Some platforms block automated clients (marked `blocked`) or require a
licence (`not_authorized`). Cineverity discloses this instead of bypassing
it — see the access matrix in `docs/partners/access-matrix.md`.

**Can I quote the score as "fake reviews"?**
No. Scores are risk signals with uncertainty, not verdicts about
individual reviewers. Cite with CI + coverage (methodology v1.0).

**Which languages are handled?**
English, Hindi and code-mixed Hinglish text are first-class (language/script
normalisation and language-aware adjustments); other languages pass through
with reduced signal confidence, recorded per review.

**How do I cite Cineverity?**
"Cineverity Methodology v1.0 (2026-12-07)" plus the run ID and coverage
status. Public reports carry their own version/changelog slug to cite.

**Where are incidents and limitations tracked?**
`/status` page (template: `docs/status-incident-template.md`), benchmark
page for published metrics, and `docs/observability.md` for SLOs.
