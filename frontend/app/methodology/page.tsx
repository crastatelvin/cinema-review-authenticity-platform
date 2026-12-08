import { PageHero } from "../../components/ui";
import { Reveal } from "../../lib/motion";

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

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Reveal>
      <section className="glass" style={{ padding: 26, marginTop: 16 }}>
        <div className="eyebrow" style={{ marginBottom: 10 }}>{title}</div>
        <div style={{ lineHeight: 1.75 }}>{children}</div>
      </section>
    </Reveal>
  );
}

export default function MethodologyPage() {
  return (
    <main className="container cv-main" style={{ maxWidth: 900 }}>
      <PageHero
        eyebrow="Methodology v1.0"
        title="Methodology"
        lead="Cite as: Cineverity Methodology v1.0 (2026-12-07) · Version 1.0 · 2026-12-07"
      />

      <Section title="The question">
        <p style={{ margin: 0 }}>
          For a film, Cineverity estimates review-authenticity risk (0–100): the likelihood that
          review activity shows signs of coordination or manufacture rather than independent
          opinion. It is a prioritisation signal with evidence — never a proof about any
          individual reviewer.
        </p>
      </Section>

      <Section title="Signals">
        <div style={{ overflowX: "auto" }}>
          <table className="cv-table">
            <thead>
              <tr><th>ID</th><th>Signal</th><th>Level</th></tr>
            </thead>
            <tbody>
              {SIGNALS.map(([id, name, level]) => (
                <tr key={id}>
                  <td><strong className="gold-text">{id}</strong></td>
                  <td>{name}</td>
                  <td className="muted">{level}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Scoring">
        <p style={{ marginTop: 0 }}>
          Per-review risk is a coverage-aware weighted mean: weights renormalize over available
          signals only — missing data widens uncertainty, it never counts as clean. Below 30
          scored reviews (or under 50% coverage) the verdict is
          <em> insufficient coverage</em> and no point estimate is published. Confidence intervals
          come from an author-cluster bootstrap (1,000 seeded resamples).
        </p>
        <p style={{ marginBottom: 0 }}>Bands: 0–24 low · 25–44 moderate · 45–64 elevated · 65–100 high.</p>
      </Section>

      <Section title="Limitations">
        <ul style={{ margin: 0, paddingLeft: 20, display: "grid", gap: 8 }}>
          <li>Indian platform coverage is partial by necessity: BookMyShow and IMDb are partner/corpus-gated.</li>
          <li>v1 models are trained on synthetic silver labels; human-labeled training supersedes them (see /benchmark caveat).</li>
          <li>Coordination signals can false-positive on genuine fan enthusiasm — hence risk bands with evidence, not verdicts.</li>
        </ul>
        <p className="muted" style={{ marginBottom: 0, marginTop: 14 }}>Full text: docs/methodology.md in the project repository.</p>
      </Section>
    </main>
  );
}
