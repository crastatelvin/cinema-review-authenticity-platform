# Source Compliance Review (P4-04)

Date: 2026-12-08 · Review scope: every collection source against
`docs/partners/data-terms.md` and `docs/partners/access-matrix.md`.

## Rules applied to all sources

Public logged-out content or licensed/partner feeds only; no authenticated
scraping, CAPTCHA solving, fingerprint spoofing, or IP rotation to defeat a
block; robots.txt and per-domain rate limits respected; blocked sources
surface as `blocked`/`not_authorized` coverage, never silently omitted.
Vendor browser use (P1-30) is default-off behind a per-domain allowlist with
a recorded `legal_basis` and a fetch audit log.

## Per-source status

| Source | Access path | Status |
|---|---|---|
| TMDB | Official API key | enabled (attribution in methodology) |
| Reddit | Official API (OAuth) | enabled within API terms/tiering |
| YouTube Data | Official API quota | enabled within quota |
| IMDb | No public API; ToS bars scraping | `not_authorized` — partnership requested via P1-33 kit |
| BookMyShow | Cloudflare-gated public site | `blocked` — disclosed coverage gap; partner feed sought |
| Koimoi | Cloudflare-gated | `blocked` — disclosed; permission sought |
| Bollywood Hungama / Times of India | Public pages, robots-respecting fetch | enabled at low rate with crawler UA |
| Letterboxd / Rotten Tomatoes | ToS-restricted / no API | `not_authorized` — licence/research access sought |
| Metacritic / Douban / X | Excluded or paid-tier only | not pursued |

## Publication rules verified in code

- Reports/datasets publish aggregates with version + changelog; raw review
  text is not redistributed (datasets are org-scoped snapshots).
- Author identifiers are salted hashes; display names are not republished.
- Evidence snippets in explain output are short and purpose-bound.
- No review text goes to external LLM providers without org opt-in;
  deployment data residency is pinned (ADR 0001).
- Corrections workflow and right-of-reply exist on public reports.

## Sign-off

Internal review completed 2026-12-08 against the data terms and access
matrix above; legal pages (Terms / Privacy / DPA) are live at
`/legal/terms`, `/legal/privacy`, `/legal/dpa`. External-counsel sign-off
and trademark clearance remain tracked under P4-11.
