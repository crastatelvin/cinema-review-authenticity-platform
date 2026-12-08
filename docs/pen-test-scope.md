# External Penetration Test — Scope & Rules of Engagement (P4-08)

Status: **prepared, not yet commissioned.** P4-08 stays open until an
external report is received and high findings are fixed and retested.
Internal prerequisite review: `docs/security-review.md` (P4-01, no high
findings open).

## Scope

- Backend API (`/api/v1/*`, auth, orgs/RBAC, API keys/scopes/quotas,
  billing stub, exports, webhooks, public reports, status/metrics).
- Server-side fetch paths (SSRF surface) in a staging environment with
  test data only.
- Frontend session handling through the `/api/backend` proxy.
- Auth flows: magic-link, session cookie, scoped API keys, plan limits.

## Out of scope

- Production data; third-party review platforms (no testing against
  BookMyShow/IMDb/etc. properties — our sources are fetch clients, not
  targets).
- Social engineering / phishing of staff; physical access.
- DoS beyond agreed load bounds (load SLOs are covered by P4-02).

## Rules of engagement

- Staging environment seeded with synthetic data; test accounts provided.
- Findings rated (critical/high/medium/low) with reproduction steps.
- Retest window included for high findings after remediation.
- Data handling: report delivered encrypted; test data wiped after.

## Acceptance tracking

| Gate | Status |
|---|---|
| Report received | pending — commission external tester |
| High findings fixed | pending (none known open internally) |
| Retest passed | pending |
