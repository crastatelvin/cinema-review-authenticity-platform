import benchmark from "../../public/benchmark/v1.json";
import { PageHero } from "../../components/ui";
import { Reveal, AnimatedBar } from "../../lib/motion";

export const metadata = {
  title: "Benchmark — Cineverity",
  description: "Held-out evaluation metrics for the committed Cineverity models on the frozen golden set.",
};

function MetricRow({ label, value, bar }: { label: string; value: React.ReactNode; bar?: number }) {
  return (
    <div style={{ padding: "13px 4px", borderBottom: "1px solid rgba(255,255,255,.06)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 16, flexWrap: "wrap" }}>
        <span className="muted">{label}</span>
        <strong className="gold-text">{value}</strong>
      </div>
      {bar !== undefined ? (
        <div style={{ marginTop: 8, maxWidth: 420 }}>
          <AnimatedBar percent={bar} height={6} />
        </div>
      ) : null}
    </div>
  );
}

export default function BenchmarkPage() {
  const deception = benchmark.deception_v1;
  const sentiment = benchmark.sentiment_v1;
  return (
    <main className="container cv-main" style={{ maxWidth: 900 }}>
      <PageHero
        eyebrow="Held-out Evaluation"
        title="Benchmark"
        lead={`Frozen golden set: ${benchmark.golden_set.n} reviews · sha256 ${benchmark.golden_set.sha256.slice(0, 16)}… · split by title (seed 42)`}
      />
      <Reveal>
        <p className="muted" style={{ textAlign: "center", margin: "0 0 8px" }}>{benchmark.caveat}</p>
      </Reveal>

      <Reveal>
        <section className="glass gold-ring" style={{ padding: 26, marginTop: 16 }}>
          <div className="eyebrow" style={{ marginBottom: 6 }}>Deception classifier v1</div>
          <MetricRow label="AUC" value={deception.auc} bar={deception.auc * 100} />
          <MetricRow label="PR-AUC" value={deception.pr_auc} bar={deception.pr_auc * 100} />
          <MetricRow label="Precision / Recall / F1" value={`${deception.precision} / ${deception.recall} / ${deception.f1}`} />
          <MetricRow label="ECE (calibrated)" value={deception.ece} />
          <MetricRow label="AUC per language" value={Object.entries(deception.auc_per_language).map(([k, v]) => `${k}: ${v}`).join(" · ")} />
        </section>
      </Reveal>

      <Reveal delayClass="reveal-d1">
        <section className="glass" style={{ padding: 26, marginTop: 16 }}>
          <div className="eyebrow" style={{ marginBottom: 6 }}>Sentiment model v1</div>
          <MetricRow label="Macro F1" value={sentiment.f1_macro} bar={sentiment.f1_macro * 100} />
          <MetricRow label="F1 per language" value={Object.entries(sentiment.f1_per_language).map(([k, v]) => `${k}: ${v}`).join(" · ")} />
          <MetricRow label="n" value={sentiment.n} />
        </section>
      </Reveal>
      <p className="muted" style={{ textAlign: "center", marginTop: 18 }}>Regenerate: <code>python -m ml.evaluation</code> (backend/)</p>
    </main>
  );
}
