export default function FlaggedReviewList() {
  return (
    <section className="glass" style={{ padding: 22, marginTop: 14 }}>
      <div className="eyebrow" style={{ marginBottom: 8 }}>Flagged Review Highlights</div>
      <p className="muted" style={{ margin: 0, lineHeight: 1.65 }}>
        Detailed flagged-review extraction is enabled when source-level review records are returned by active scrapers.
      </p>
    </section>
  );
}
