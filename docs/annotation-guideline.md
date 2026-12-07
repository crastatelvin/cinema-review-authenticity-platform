# Annotation Guideline v1 (P2-01)

Gold labels for the deceptive-review classifier. Annotators see one
review at a time (text, rating, platform) — never the engine's score.

## Labels

- **organic** — plausibly a genuine, independent viewer opinion.
  Includes: mixed feelings, sarcasm, specific praise *or* criticism,
  genuine hype, short reactions ("mast", "🔥🔥"), hedged takes, and
  reviews containing a stray marketing phrase used naturally.
- **deceptive** — signs the text was manufactured or coordinated:
  template/PR phrasing repeated generically, text copied from another
  review, rating that flatly contradicts the text, or content that
  reads as promotion rather than opinion.
- **uncertain** — cannot decide from the text alone. Use sparingly;
  prefer a best judgment with low confidence.

## Decision order

1. Does the rating contradict the words? → deceptive lean.
2. Is the text generic template language ("blockbuster of the year",
   "paisa vasool", "must watch") without specific, checkable detail
   about *this* film? → deceptive lean.
3. Does it contain specific detail (a scene, a performance choice, a
   concrete flaw)? → organic, even if enthusiastic or harsh.
4. Sarcasm and irony judge by intended meaning, not surface words.

## Confidence

0.9+ certain · 0.7 fairly sure · 0.5 guessing. Add a note when a
review is genuinely borderline — notes are reviewed in adjudication.

## Quality bar

Pilot target: pairwise Cohen's κ ≥ 0.6 on shared reviews before
labels are trusted for training (P2-02). Disagreements get a third
adjudicator label; original labels are never overwritten, only
superseded by newer rows from the same annotator.
