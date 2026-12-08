# Launch Checklist (P4-12)

Each item needs evidence (command output, screenshot, or registry entry)
before sign-off. Items marked `ready` are implemented in-repo; `pending`
items are production-infrastructure actions for the operator.

| Item | Status | Evidence / where |
|---|---|---|
| DNS (apex + www → host) | pending (prod) | registrar console screenshot |
| TLS (cert ≥90d validity, auto-renew, HSTS) | pending (prod) | `openssl s_client` / SSL Labs |
| SPF | pending (prod DNS) | `dig TXT` output |
| DKIM (mail signing key in DNS) | pending (prod DNS) | `dig TXT` selector output |
| DMARC (p=quarantine→reject ramp) | pending (prod DNS) | `dig TXT _dmarc` output |
| robots.txt | ready | `app/robots.ts` → `/robots.txt` (disallows /api/, /app/) |
| sitemap.xml | ready | `app/sitemap.ts` → `/sitemap.xml` |
| Consent banner | ready | `components/ConsentBanner.tsx` (essential-only; choice in localStorage) |
| Backup keys / first backup + restore drill | ready (drill done) | `docs/backup-restore.md` (RPO/RTO measured) |
| Signed images only | ready | `ops/verify-and-deploy.sh` refuses unsigned |
| Smoke tests on prod | ready (tool) | `scripts/smoke_test.py` — run post-deploy, paste output |
| Status page live | ready | `/status` + `docs/status-incident-template.md` |
| Legal pages live | ready | `/legal/terms`, `/legal/privacy`, `/legal/dpa` |
| Secret rotation (all keys from `.env.example` placeholders) | pending (prod) | vault/secret-manager entries; prod boot refuses placeholders (P4-01) |
| Monitoring/alerts wired (Prometheus scrape + paging) | ready (config) | `ops/prometheus/alert-rules.yml`, `docs/observability.md` |

Sign-off: pending production evidence for DNS/TLS/SPF/DKIM/DMARC and
secret rotation. P4-12 stays open until the operator records that
evidence here.
