# ADR 0001 — Data Residency (P3-19)

Status: Accepted (v1.0, 2026-12-08)

## Context

Cineverity processes personal data under India's DPDP Act 2023:
account emails, pseudonymised reviewer identifiers, and review text
collected from Indian platforms. Hosting region determines which
jurisdictions' transfer rules apply and where backups live.

## Decision

1. **Region is pinned per deployment** via `DATA_RESIDENCY_REGION`
   and recorded at deploy time; it is never changed silently.
2. **Default for India-facing deployments: an India region** (or the
   closest region the provider offers with contractual DPDP terms)
   for Postgres, Redis snapshots, object storage and backups.
3. **Cross-border transfer** (e.g. external LLM providers in the AI
   gateway, P3-10) happens only with explicit org opt-in, is logged
   in the audit log, and excludes raw review text unless the org
   enables it.
4. **Retention ceilings still apply cross-region:** raw review text
   90 days default, author identifiers salted-hashed, erasure within
   30 days of a verified request (docs/partners/data-terms.md).

## Consequences

- Deployment runbooks must state the region next to the environment
  name (P4-06 checklist).
- A future region change is a migration project (data export,
  re-encryption, cutover), not a config flip.
- The public status page (/status) does not disclose region;
  residency is contractual, not marketing copy.
