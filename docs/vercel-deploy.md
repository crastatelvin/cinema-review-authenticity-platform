# Hosting on Vercel (frontend) + public backend

Cineverity splits cleanly for Vercel:

- **Frontend (Next.js) → Vercel.** Static/client pages + the server-side
  proxy route. This is what visitors use.
- **Backend (FastAPI + Celery + Redis + Postgres/pgvector) → any public
  Docker host** (Fly.io, Render, Railway, Hetzner/VPS, …). It cannot run
  on Vercel serverless: Celery workers, Redis, and long analysis jobs
  need long-lived processes. The frontend talks to it over HTTPS via the
  proxy — no code changes needed.

```text
Browser ──▶ Vercel (Next.js frontend + /api/backend proxy)
                 │  BACKEND_URL + API_KEY (server-only env)
                 ▼
        Public backend host ──▶ Celery workers ──▶ Postgres+pgvector / Redis
```

## 1. Deploy the backend publicly (once)

Any Docker host works. With Docker Compose on a VPS/Fly/Render:

```bash
cp .env.example .env   # set strong secrets + provider keys you own
docker compose up --build -d
docker compose exec backend alembic upgrade head
curl https://<your-backend-host>/health
```

Set `ALLOW_CORS_ORIGINS=https://<your-vercel-domain>` on the backend
(the proxy is server-to-server, so CORS is only for direct-BYOK cases).

## 2. Deploy the frontend on Vercel

Option A — Root Directory = `frontend` (simplest, recommended):
vercel.com → Add New → Project → import this repo →
**Root Directory: `frontend`** → deploy. `frontend/vercel.json` pins
the Next.js framework and the `bom1` (Mumbai) region.

Option B — repo-root import using the root `vercel.json`
(install/build commands `cd frontend …`, output `frontend/.next`).

Environment variables (Project Settings → Environment Variables,
**server-only — never `NEXT_PUBLIC_*`**):

| Variable | Value |
|---|---|
| `BACKEND_URL` | `https://<your-backend-host>` (no trailing path) |
| `API_KEY` | a backend API key (operator/legacy key or a scoped key you minted) |
| `NEXT_PUBLIC_SITE_URL` | `https://<your-vercel-domain>` (metadata/OG only — not a secret) |

Redeploy after changing env vars. Smoke-check: open the site, run a
name search (“Jawan”), confirm the run completes on the result page.

## 3. Bring-your-own-keys (BYOK), browser-only

In **Settings → Your provider keys**, each visitor can paste their own
TMDB / YouTube / OMDb / Reddit / OpenAI keys:

- Saved **only in their browser's localStorage** (`cineverity-byok-v1`) —
  never in the Cineverity database.
- **Test** buttons call the provider directly from the browser and show
  pass/fail inline.
- On analysis/chat requests the keys ride along as `x-cv-provider-*`
  headers through the proxy. Resolve uses the TMDB key immediately;
  for async runs the worker parks are held in Redis with a 10-minute
  TTL, read once at fetch time, then deleted (`app/services/byok.py`).
- **Clear all keys** wipes the browser store instantly.

Visitors without keys still get the key-free Wikipedia fallback path.
