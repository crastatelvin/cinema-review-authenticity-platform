# Training & Data Licence Register (P2-17)

Every dataset this project uses or plans to use, with its licence,
use basis, and handling rules. Keep in sync with
`docs/partners/access-matrix.md` (source access) and
`docs/partners/data-terms.md` (retention/publication).

| Dataset | Source | Licence / terms | Use basis in Cineverity | Redistribution | Status |
|---|---|---|---|---|---|
| Synthetic India corpus | Generated in-repo (`backend/scripts/generate_corpus.py`, seed 42) | Own generation | Pipeline development, CI fixtures, silver pretraining | Committed in repo | active |
| TMDB movie/review API data | Official TMDB API | TMDB terms: non-commercial use with attribution; raw data redistribution restricted | Title resolution + review ingestion via API (P1-08) | Aggregates + short evidence snippets only | active |
| Reddit API data | Official Reddit API (OAuth) | Reddit Data API terms; paid tiers for volume; no raw-content redistribution | Submissions/comments via API (P1-09) | Aggregates only | active |
| YouTube Data API comments | Official YouTube Data API v3 | Developer policies; quota-bound (10k units/day default) | Trailer comment ingestion (P1-10) | Aggregates only | active |
| IMDb non-commercial datasets | datasets.imdbws.com | Research/non-commercial title data licence | Title metadata bridging only | No | planned (P1-11 corpus mode) |
| IMDb review research corpus (50k) | Academic release (JHU) | Research use; redistribution restricted | Optional corpus-mode training/eval (P1-11) | No | planned, not downloaded |
| YelpCHI / deceptive-opinion corpora | Academic releases | Research use | Transfer-pretraining candidates (P2-02+) | No | planned, not downloaded |
| BookMyShow reviews | Partner feed (pending) | No licence yet — site bot-protected, ToS-restricted | Partner-gated adapter (P1-12), disabled by default | No | blocked (access matrix) |
| Human annotations (P2-01) | Annotators under project guideline v1 | Project-owned; annotator agreement recorded | Training gold labels, κ tracking | Internal; aggregates published | active (synthetic pilot; human pilot pending) |

## Rules

- A dataset with no row here may not be used for training or evaluation.
- "Planned, not downloaded" datasets must not appear in any artifact
  manifest until downloaded under their terms and this register is updated.
- Raw review text is never redistributed (see data-terms.md); published
  evidence is limited to <25-word snippets with platform attribution.
