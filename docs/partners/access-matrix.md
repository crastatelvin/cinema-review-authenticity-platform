# Source Access Matrix

Living document. Update on every contact, decision, or terms change.
Status: `open` · `requested` · `granted` · `licensed` · `blocked` · `not_authorized`.

| Source | Public access | What we need | Ask | Terms / constraints | Contact | Status | Last contact |
|---|---|---|---|---|---|---|---|
| TMDB | Official API, free key | Reviews, title metadata, release date, language | Standard API terms | Attribution required; rate limits | — | open | — |
| Reddit | Official API (OAuth) | Threads + comments with timestamps | Research-tier access if volume requires | Paid tiers; no redistribution of raw content | — | open | — |
| YouTube Data | Official API, quota | Trailer comments with timestamps | Default quota sufficient initially | 10k units/day default; attribution | — | open | — |
| IMDb | No public API since 2018; datasets lack review text | Review text, timestamps, ratings | Research/partner feed, or licence | ToS bars scraping | — | not_authorized | — |
| BookMyShow | Public site behind Cloudflare; reviews client-rendered | Review text, rating, date, verified flag, city | Partner/research feed with rate limits | ToS; no authenticated scraping | — | blocked | 2026-12-07 |
| Koimoi | Public pages behind Cloudflare | Review text, rating, date | Permission to fetch review pages at low rate | ToS | — | blocked | 2026-12-07 |
| Bollywood Hungama | Public pages | Review text, rating, date | Permission to fetch review pages | ToS | — | open | — |
| Times of India | Public pages | Review text, rating, date | Permission to fetch review pages | ToS | — | open | — |
| Letterboxd | Public pages, ToS-restricted | Reviews, ratings, dates | Research access | ToS bars scraping | — | not_authorized | — |
| Rotten Tomatoes | No public API; historical corpus only | Current review text | Licence or corpus access | Fandango/Comcast terms | — | not_authorized | — |
| Metacritic | No public API, heavily protected | — | Not pursued | — | — | excluded | — |
| Douban | API closed since 2019 | — | Not pursued | — | — | excluded | — |
| X / Twitter | Paid API | Posts about titles | Academic/research tier pricing | Cost, redistribution limits | — | open | — |

## Rules

- No source is enabled without a compliance row (`license_status`, `robots_policy`, `tos_url`, `reviewed_by`, `reviewed_at`).
- `blocked` is a legitimate, displayed coverage state. It is not a bug and not a reason to escalate.
- No authenticated scraping, no CAPTCHA solving, no IP rotation to defeat a block.
- Record the exact ask and the exact answer. Verbal permission is not permission.
