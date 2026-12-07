# BookMyShow JSON discovery spike (P1-32)

Date: 2026-12-07 · Status: completed spike, implementation in P1-12
(`BookMyShowSource` in `backend/app/scrapers/scraped_sources.py`).

## Question

Do BookMyShow (BMS) movie pages deliver reviews as an embedded JSON
payload or an XHR endpoint that a permitted fetch could parse —
instead of fragile DOM scraping?

## Measured access reality

Plain HTTP with a real desktop UA (2026-12-07, see IMPLEMENTATION_PLAN §7.5):

| URL | Result | Body |
|---|---|---|
| `in.bookmyshow.com/movies/jawan/ET00323244` | 403 | Cloudflare "Just a moment…" challenge |
| `imdb.com/title/tt15354916/reviews/` | 202, 0 bytes | bot wall |
| `koimoi.com/reviews/...` | 403 | Cloudflare challenge |

Conclusion: the public BMS page cannot be fetched by a plain HTTP
client at all. There is no payload to discover until access exists.

## What the spike established

1. **No discoverable public endpoint without access.** BMS is a
   Next.js-style client-rendered app, so reviews almost certainly
   arrive as embedded `__NEXT_DATA__` JSON and/or XHR calls made by
   the site's own frontend. That shape is a hypothesis, not a verified
   fact: confirming an endpoint name, parameters or auth requirement
   would require interacting with the challenged page, which the
   no-evasion policy (UPGRADE_PLAN §8.5) forbids doing programmatically.
2. **The extraction contract is defined anyway.** The P1-12 adapter
   parses, in order: schema.org `Review` JSON-LD (body, `ratingValue`,
   `datePublished`, author), embedded `__NEXT_DATA__` JSON (review
   text, rating/starRating, date, `verified` where exposed), then DOM
   selectors as a last resort. Fixture tests cover both JSON paths.
3. **Auth requirements are unknown and must stay that way** until BMS
   answers the partnership request (docs/partners/request-email.md).
   Policy: no authenticated scraping, ever. If a partner feed is
   granted, its documented parameters replace this spike's unknowns.

## ToS position

- BMS terms restrict automated collection; the site signals that
  intent with a bot challenge. The adapter is therefore **disabled by
  default** (`ENABLE_SCRAPED_SOURCES=false`) and the planner keeps BMS
  partner-gated (`license_status=blocked` in the registry, P1-31).
- Permitted uses today: a user-supplied URL fetched politely with the
  JSON extractors above, and fixture-based tests.
- Blocked state is surfaced in run coverage (`blocked` /
  `not_authorized`), never silently omitted (P1-29).

## Verification path (when access exists)

1. Partner confirms a feed/API or written fetch permission.
2. Record endpoint shape, parameters, rate limits and auth in
   `docs/partners/access-matrix.md`.
3. Flip the registry row to `licensed`, enable in the planner
   (P1-30 vendor backend only if a browser becomes necessary), and
   re-run the P1-12 fixture tests against captured permitted pages.
