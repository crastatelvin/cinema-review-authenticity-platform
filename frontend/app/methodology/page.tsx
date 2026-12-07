export const metadata = {
  title: "Methodology — Cineverity",
  description: "How Cineverity measures review-authenticity risk: signals, scoring, calibration, coverage and limitations (v1.0).",
};

const SIGNALS: Array<[string, string, string]> = [
  ["S1", "Deceptive-review probability", "review"],
  ["S2", "Duplication (exact / embedding / cross-script / MinHash clusters)", "review"],
  ["S3", "Template & PR phrase reuse", "review"],
  ["S4", "Temporal coordination (bursts, pre-release, hour entropy)", "platform"],
  ["S5", "Rating–text mismatch", "review"],
  ["S6", "Rating distribution anomaly", "platform"],
  ["S7", "Author concentration", "review + platform"],
  ["S8", "Cross-platform divergence", "platform"],
  ["S9", "Language-mix anomaly", "platform"],
  ["S10", "Verified-ratio anomaly", "platform"],
  ["S11", "Brigade / competitor targeting", "platform"],
  ["S12", "Coordination graph", "platform"],
];

export default function MethodologyPage() {
  return (
    <main className="container" style={{ padding: "36px 0 64px", maxWidth: 860 }}>
      <h1>Methodology</h1>
      <p className="muted">Version 1.0 · 2026-12-07 · Cite as: Cineverity Methodology v1.0 (2026-12-07)</p>

      <section className="panel" style={{ padding: 18, marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>The question</h2>
        <p>
          For a film, Cineverity estimates review-authenticity risk (0–100): the likelihood that
          review activity shows signs of coordination or manufacture rather than independent
          opinion. It is a prioritisation signal with evidence — never a proof about any
          individual reviewer.
        </p>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Signals</h2>
        <table>
          <thead>
            <tr><th>ID</th><th>Signal</th><th>Level</th></tr>
          </thead>
          <tbody>
            {SIGNALS.map(([id, name, level]) => (
              <tr key={id}><td>{id}</td><td>{name}</td><td>{level}</td></tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Scoring</h2>
        <p>
          Per-review risk is a coverage-aware weighted mean: weights renormalize over available
          signals only — missing data widens uncertainty, it never counts as clean. Below 30
          scored reviews (or under 50% coverage) the verdict is
          <em> insufficient coverage</em> and no point estimate is published. Confidence intervals
          come from an author-cluster bootstrap (1,000 seeded resamples).
        </p>
        <p>Bands: 0–24 low · 25–44 moderate · 45–64 elevated · 65–100 high.</p>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Limitations</h2>
        <ul>
          <li>Indian platform coverage is partial by necessity: BookMyShow and IMDb are partner/corpus-gated.</li>
          <li>v1 models are trained on synthetic silver labels; human-labeled training supersedes them (see /benchmark caveat).</li>
          <li>Coordination signals can false-positive on genuine fan enthusiasm — hence risk bands with evidence, not verdicts.</li>
        </ul>
        <p className="muted">Full text: docs/methodology.md in the project repository.</p>
      </section>
    </main>
  );
}
