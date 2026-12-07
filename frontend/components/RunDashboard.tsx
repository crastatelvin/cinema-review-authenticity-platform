interface PlatformResult {
  risk: number | null;
  band: string | null;
  n: number;
  n_scored: number;
  coverage: number;
  status: string;
  ci_low?: number | null;
  ci_high?: number | null;
}

interface StageRow {
  stage: string;
  source_key: string | null;
  status: string;
  error: string | null;
}

export interface V2Run {
  run_id: number;
  status: string;
  input_type: string;
  input_value: string;
  stats: {
    reviews?: number;
    coverage?: { status: string; coverage_ratio?: number };
    aggregation?: {
      risk_overall: number | null;
      band: string | null;
      ci_low: number | null;
      ci_high: number | null;
      status: string;
      n_reviews: number;
      platforms: Record<string, PlatformResult>;
    } | null;
  } | null;
  stages?: StageRow[];
}

export default function RunDashboard({ run }: { run: V2Run }) {
  const aggregation = run.stats?.aggregation ?? null;
  const coverage = run.stats?.coverage;
  const risk = aggregation?.risk_overall ?? null;

  return (
    <main className="container" style={{ padding: "36px 0 64px" }}>
      <h2 style={{ marginTop: 0 }}>Run #{run.run_id}</h2>
      <p className="muted" style={{ marginTop: -8 }}>
        {run.input_value} · status: {run.status}
        {coverage ? ` · coverage: ${coverage.status}` : ""}
      </p>

      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
        <section className="panel" style={{ padding: 18 }}>
          <h4 style={{ marginTop: 0 }}>Coordination risk</h4>
          {risk !== null ? (
            <>
              <p style={{ fontSize: 40, margin: "4px 0" }}>{Math.round(risk)}</p>
              <p className="muted">
                band: {aggregation?.band}
                {aggregation?.ci_low != null && aggregation?.ci_high != null
                  ? ` · 95% CI ${Math.round(aggregation.ci_low)}–${Math.round(aggregation.ci_high)}`
                  : ""}
              </p>
            </>
          ) : (
            <p className="muted">
              {aggregation?.status === "insufficient_coverage"
                ? "Insufficient coverage for a point estimate."
                : "Scoring in progress…"}
            </p>
          )}
          <p className="muted">Reviews: {aggregation?.n_reviews ?? run.stats?.reviews ?? 0}</p>
        </section>

        {aggregation &&
          Object.entries(aggregation.platforms).map(([platform, result]) => (
            <section className="panel" style={{ padding: 18 }} key={platform}>
              <h4 style={{ marginTop: 0 }}>{platform}</h4>
              <p style={{ fontSize: 28, margin: "4px 0" }}>
                {result.risk !== null ? Math.round(result.risk) : "—"}
              </p>
              <p className="muted">
                {result.band ?? result.status} · n={result.n} scored={result.n_scored}
                {result.ci_low != null && result.ci_high != null
                  ? ` · CI ${Math.round(result.ci_low)}–${Math.round(result.ci_high)}`
                  : ""}
              </p>
            </section>
          ))}
      </div>

      {run.stages && run.stages.length > 0 ? (
        <section className="panel" style={{ marginTop: 14, padding: 18 }}>
          <h4 style={{ marginTop: 0 }}>Pipeline stages</h4>
          <ol style={{ margin: 0, paddingLeft: 18 }}>
            {run.stages.map((stage, idx) => (
              <li key={`${stage.stage}-${stage.source_key ?? "main"}-${idx}`} className="muted">
                {stage.stage}
                {stage.source_key ? ` · ${stage.source_key}` : ""} — {stage.status}
                {stage.error ? ` (${stage.error})` : ""}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
    </main>
  );
}
