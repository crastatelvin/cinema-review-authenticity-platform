# Data Terms — Internal Draft

Rules Cineverity applies to any review data it collects or receives. Reviewed before enabling a source.

## Collection

- Only public, logged-out content, or data provided under an agreement.
- No authenticated sessions, no CAPTCHA solving, no IP rotation to defeat a block.
- Respect `robots.txt`, `Retry-After`, and per-domain rate limits.
- Identify the crawler with a real User-Agent and a contact page.

## Storage

- Raw review text: encrypted at rest, access-limited, default retention 90 days.
- Author identifiers: salted hash; salt rotated quarterly; display names not republished.
- Provenance: source, URL, fetched_at, raw hash, parser version, policy version.
- Backups encrypted; restore tested quarterly.

## Publication

- Aggregates, counts, risk values, confidence intervals, coverage statements.
- Evidence snippets under 25 words, attributed to platform and date, never to an individual.
- No full review text in public reports or datasets without written permission.
- No claim that a named individual is fake.

## Erasure and correction

- GDPR/DPDP requests: locate by hash, delete raw text and derived features within 30 days.
- Corrections: published reports carry a version and a changelog.
- Source removal request: stop collection, purge raw text within 30 days, retain only aggregates already published.

## Third parties

- No review text sent to external LLM providers unless the organisation explicitly opts in.
- Subprocessors listed publicly; DPAs in place.

## Review

- Legal review before enabling a new source.
- Annual review of this document and the retention settings.
