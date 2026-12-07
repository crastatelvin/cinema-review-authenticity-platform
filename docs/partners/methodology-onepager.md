# Cineverity — Methodology One-Pager

## What we measure

Cineverity estimates **review-authenticity risk** for a film: the likelihood that review activity around a title shows signs of coordination or manipulation rather than independent opinion.

Signals include:

- deceptive-review classifier output (calibrated probability)
- near-duplicate and template text reuse
- release-window timing anomalies (pre-release reviews, bursts, low hour-of-day entropy)
- rating–text inconsistency
- rating-distribution shape against a language/genre/year baseline
- reviewer concentration (aggregate, pseudonymised)
- cross-platform divergence
- language-mix anomalies
- coordination-graph components

## What we do not claim

- We do not identify individual reviewers as fake.
- We do not assert that a film bought reviews.
- We do not publish full review text without permission.
- A risk score is not proof; it is a prioritisation signal with a confidence interval and a coverage statement.

## How data is handled

- Reviewer identifiers are salted-hashed; display names are not republished.
- Raw review text is retained for a configurable period (default 90 days) and is not redistributed.
- Published outputs contain aggregates, counts, risk values, and short evidence snippets (< 25 words) for verification.
- GDPR/DPDP erasure requests are honoured.

## What we ask a platform for

- Read access to public review data for research titles, at an agreed rate.
- Fields: review text, rating, timestamp, language, verified/purchase flag where it exists, pseudonymous author ID.
- Permission to publish aggregates and short evidence snippets, with attribution.
- A named contact for terms questions.

## Reproducibility

Every run stores source versions, model versions, config hash, seed, and fetch timestamps, so a published result can be re-derived. Coverage gaps are reported alongside the score.

## Contact

`research@<domain>` — replace before sending.
