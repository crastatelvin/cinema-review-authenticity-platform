import benchmark from "../../public/benchmark/v1.json";

export const metadata = {
  title: "Benchmark — Cineverity",
  description: "Held-out evaluation metrics for the committed Cineverity models on the frozen golden set.",
};

export default function BenchmarkPage() {
  const deception = benchmark.deception_v1;
  const sentiment = benchmark.sentiment_v1;
  return (
    <main className="container" style={{ padding: "36px 0 64px" }}>
      <h1>Benchmark</h1>
      <p className="muted">
        Frozen golden set: {benchmark.golden_set.n} reviews · sha256{" "}
        <code>{benchmark.golden_set.sha256.slice(0, 16)}…</code> · split by title (seed 42)
      </p>
      <p className="muted">{benchmark.caveat}</p>

      <section className="panel" style={{ padding: 18, marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>Deception classifier v1</h2>
        <table>
          <tbody>
            <tr><td>AUC</td><td>{deception.auc}</td></tr>
            <tr><td>PR-AUC</td><td>{deception.pr_auc}</td></tr>
            <tr><td>Precision / Recall / F1</td><td>{deception.precision} / {deception.recall} / {deception.f1}</td></tr>
            <tr><td>ECE (calibrated)</td><td>{deception.ece}</td></tr>
            <tr><td>AUC per language</td><td>{Object.entries(deception.auc_per_language).map(([k, v]) => `${k}: ${v}`).join(" · ")}</td></tr>
          </tbody>
        </table>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Sentiment model v1</h2>
        <table>
          <tbody>
            <tr><td>Macro F1</td><td>{sentiment.f1_macro}</td></tr>
            <tr><td>F1 per language</td><td>{Object.entries(sentiment.f1_per_language).map(([k, v]) => `${k}: ${v}`).join(" · ")}</td></tr>
            <tr><td>n</td><td>{sentiment.n}</td></tr>
          </tbody>
        </table>
      </section>
      <p className="muted">Regenerate: <code>python -m ml.evaluation</code> (backend/)</p>
    </main>
  );
}
