"use client";

import { useEffect, useState } from "react";
import { Badge } from "@astryxdesign/core/Badge";
import { AnimatedBar, Reveal } from "../lib/motion";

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

/** 0–100 scale; sub-1 risks keep decimals instead of rounding to a misleading 0. */
export function fmtRisk(v: number): string {
  return v !== 0 && Math.abs(v) < 1 ? v.toFixed(2) : String(Math.round(v));
}

function bandVariant(band: string | null): "error" | "warning" | "info" | "success" | "neutral" {
  if (band === "high" || band === "critical") return "error";
  if (band === "elevated" || band === "moderate") return "warning";
  if (band === "low") return "success";
  return "neutral";
}

function RiskGauge({ value }: { value: number }) {
  const [fill, setFill] = useState(0);
  useEffect(() => {
    const raf = requestAnimationFrame(() => setFill(Math.max(0, Math.min(100, value))));
    return () => cancelAnimationFrame(raf);
  }, [value]);
  const size = 170;
  const stroke = 12;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const half = c / 2;
  const tone = value >= 65 ? "var(--bad)" : value >= 40 ? "var(--warn)" : value >= 20 ? "var(--info)" : "var(--good)";
  return (
    <svg width={size} height={size / 2 + stroke} viewBox={`0 0 ${size} ${size / 2 + stroke}`} aria-hidden style={{ display: "block", margin: "0 auto" }}>
      <path d={`M ${stroke} ${size / 2} A ${r} ${r} 0 0 1 ${size - stroke} ${size / 2}`} fill="none" stroke="rgba(255,255,255,.09)" strokeWidth={stroke} strokeLinecap="round" />
      <path
        d={`M ${stroke} ${size / 2} A ${r} ${r} 0 0 1 ${size - stroke} ${size / 2}`}
        fill="none" stroke={tone} strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={`${half} ${c}`} strokeDashoffset={half - (half * fill) / 100}
        style={{ transition: "stroke-dashoffset 1.5s cubic-bezier(.22,.9,.32,1)", filter: `drop-shadow(0 0 10px ${tone}77)` }}
      />
    </svg>
  );
}

export default function RunDashboard({ run }: { run: V2Run }) {
  const aggregation = run.stats?.aggregation ?? null;
  const coverage = run.stats?.coverage;
  const risk = aggregation?.risk_overall ?? null;
  const platforms = aggregation ? Object.entries(aggregation.platforms) : [];

  return (
    <main className="container cv-main">
      <Reveal>
        <div style={{ marginBottom: 22 }}>
          <div className="eyebrow" style={{ marginBottom: 8 }}>Analysis Run</div>
          <h2 style={{ margin: "0 0 8px", fontSize: "clamp(28px,4vw,42px)" }}>Run #{run.run_id}</h2>
          <p className="muted" style={{ margin: 0, wordBreak: "break-all" }}>
            {run.input_value} · status: {run.status}
            {coverage ? ` · coverage: ${coverage.status}` : ""}
          </p>
        </div>
      </Reveal>

      <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))" }}>
        <Reveal>
          <section className="glass gold-ring lift" style={{ padding: 24, textAlign: "center", height: "100%" }}>
            <h3 style={{ margin: "0 0 6px" }} className="eyebrow">Coordination risk</h3>
            {risk !== null ? (
              <>
                <RiskGauge value={risk} />
                <div style={{ fontSize: 52, fontWeight: 800, marginTop: -52, lineHeight: 1 }}>{fmtRisk(risk)}</div>
                <div style={{ marginTop: 10, display: "flex", gap: 8, justifyContent: "center", flexWrap: "wrap" }}>
                  <Badge variant={bandVariant(aggregation?.band ?? null)} label={`band: ${aggregation?.band ?? "—"}`} />
                </div>
                <p className="muted" style={{ margin: "10px 0 0" }}>
                  {aggregation?.ci_low != null && aggregation?.ci_high != null
                    ? `95% CI ${fmtRisk(aggregation.ci_low)}–${fmtRisk(aggregation.ci_high)}`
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
            <p className="muted" style={{ margin: "12px 0 0" }}>Reviews: {aggregation?.n_reviews ?? run.stats?.reviews ?? 0}</p>
          </section>
        </Reveal>

        {platforms.map(([platform, result], i) => (
          <Reveal key={platform} delayClass={`reveal-d${(i % 3) + 1}`}>
            <section className="glass lift" style={{ padding: 22, height: "100%" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <h3 style={{ margin: 0 }}>{platform}</h3>
                <Badge variant={bandVariant(result.band)} label={result.band ?? result.status} />
              </div>
              <p style={{ fontSize: 36, fontWeight: 750, margin: "12px 0 4px" }} className={result.risk !== null && result.risk >= 65 ? "" : undefined}>
                <span className={result.risk !== null && result.risk < 65 ? "gold-text" : undefined}>
                  {result.risk !== null ? fmtRisk(result.risk) : "—"}
                </span>
              </p>
              <AnimatedBar percent={result.risk ?? 0} color={result.risk !== null && result.risk >= 65 ? "var(--bad)" : "var(--cv-gold)"} />
              <p className="muted" style={{ margin: "12px 0 0", fontSize: 13.5 }}>
                n={result.n} scored={result.n_scored}
                {result.ci_low != null && result.ci_high != null
                  ? ` · CI ${fmtRisk(result.ci_low)}–${fmtRisk(result.ci_high)}`
                  : ""}
              </p>
            </section>
          </Reveal>
        ))}
      </div>

      {run.stages && run.stages.length > 0 ? (
        <Reveal>
          <section className="glass" style={{ marginTop: 16, padding: 24 }}>
            <h3 style={{ marginTop: 0 }}>Pipeline stages</h3>
            <ol style={{ margin: 0, paddingLeft: 0, listStyle: "none", display: "grid", gap: 2 }}>
              {run.stages.map((stage, idx) => (
                <li
                  key={`${stage.stage}-${stage.source_key ?? "main"}-${idx}`}
                  className="muted"
                  style={{ display: "flex", gap: 12, alignItems: "baseline", padding: "7px 10px", borderRadius: 10 }}
                >
                  <span
                    aria-hidden
                    style={{
                      width: 9, height: 9, borderRadius: "50%", flexShrink: 0, transform: "translateY(-1px)",
                      background: stage.status === "completed" ? "var(--good)" : stage.status === "failed" ? "var(--bad)" : "transparent",
                      border: `1.5px solid ${stage.status === "completed" ? "var(--good)" : stage.status === "failed" ? "var(--bad)" : "#5b6474"}`,
                      boxShadow: stage.status === "completed" ? "0 0 10px rgba(95,214,139,.55)" : stage.status === "failed" ? "0 0 10px rgba(255,125,156,.55)" : "none",
                    }}
                  />
                  <span>
                    {stage.stage}
                    {stage.source_key ? ` · ${stage.source_key}` : ""} — {stage.status}
                    {stage.error ? ` (${stage.error})` : ""}
                  </span>
                </li>
              ))}
            </ol>
          </section>
        </Reveal>
      ) : null}
    </main>
  );
}
