# Security Review (P4-01)

Date: 2026-12-08 · Scope: backend API, scrapers/renderer fetch paths,
auth, exports. Method: manual code audit + regression tests
(`backend/tests/test_security_hardening.py`). External penetration test
is P4-08; this review found no remaining high-severity issues after fixes.

## Findings fixed

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | High | SSRF: user-supplied URLs were fetched server-side (generic web scraper, robots.txt probe, HTTP/Playwright renderer) with no host validation — loopback/private/metadata addresses reachable, redirects unchecked. | `app/core/url_safety.py`: http/https only, no embedded credentials, hosts must resolve only to public IPs (fail closed). Wired into `HttpBackend` (every redirect hop re-validated), `PlaywrightBackend`, `BaseReviewSource.can_fetch`/`fetch_json`. Opt-out: `FETCH_ALLOW_PRIVATE_HOSTS=true` (local dev only). |
| 2 | High | Hardcoded legacy key `dev-key` accepted in every environment (`VALID_API_KEYS`). | Removed; `_legacy_key_accepted` honours `dev-key` only outside production, otherwise an explicitly configured `LEGACY_API_KEY`; constant-time compare. |
| 3 | Medium | Default dev salts/keys (`*-change-me`) only warned at startup; production could boot on known secrets. | `production_secret_problems()` — `app.main` refuses to start in production with placeholder `AUTHOR_HASH_SALT`/`CURSOR_SIGNING_KEY`. |
| 4 | Medium | CSV exports (run reviews, datasets, usage) vulnerable to spreadsheet formula injection via review text starting with `= + - @`. | `_csv_safe()` prefixes such cells with `'` in all three writers. |

## Reviewed, no change needed

- SQL: ORM everywhere; the only raw `text()` is `SELECT 1` health check.
- No `eval`/`exec`/shell invocation in backend code.
- `/metrics` is behind `require_api_key` (P0-09); admin audit endpoint is admin-only.
- Scoped API keys are hashed, quota-checked, and scope-enforced; session
  cookie is HttpOnly/SameSite=Lax, Secure in production.
- CORS origins come from env (default localhost only).
- No `NEXT_PUBLIC_*` secrets; browser only talks to the server proxy.
- Vendor browser backend (P1-30) is default-off with domain allowlist +
  legal-basis gate and fetch audit log.

## Residual / tracked elsewhere

- External penetration test and retest: P4-08.
- TLS termination, SPF/DKIM/DMARC, DNS hardening: infra, P4-12.
- Image signing/SBOM enforcement in deploy: P4-09.
