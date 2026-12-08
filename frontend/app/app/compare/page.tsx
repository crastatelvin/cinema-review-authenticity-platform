"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { compareRuns } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";
import { ErrorBanner, LoadingRows, PageHero } from "../../../components/ui";
import { Reveal } from "../../../lib/motion";

type Comparison = {
  run_id: number;
  status: string;
  input_value: string;
  risk_overall: number | null;
  band: string | null;
  ci_low: number | null;
  ci_high: number | null;
  coverage_status: string | null;
  delta_vs_first: number | null;
  platforms: Record<string, number | null>;
};

function bandVariant(band: string | null): "error" | "warning" | "success" | "neutral" {
  if (band === "high" || band === "critical") return "error";
  if (band === "elevated" || band === "moderate") return "warning";
  if (band === "low") return "success";
  return "neutral";
}

function CompareView() {
  const { t } = useI18n();
  const searchParams = useSearchParams();
  const initial = searchParams.get("runs") ?? "";
  const [input, setInput] = useState(initial);
  const [rows, setRows] = useState<Comparison[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function load(raw: string) {
    const ids = raw.split(",").map((s) => Number.parseInt(s.trim(), 10)).filter((n) => Number.isFinite(n));
    if (ids.length === 0) {
      setError(t("compare.lead"));
      return;
    }
    try {
      setLoading(true);
      setError("");
      const data = await compareRuns(ids.slice(0, 5));
      setRows(data.comparisons ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
      setRows([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (initial.trim()) void load(initial);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initial]);

  const platforms = Array.from(new Set(rows.flatMap((r) => Object.keys(r.platforms ?? {})))).sort();

  return (
    <main className="container cv-main">
      <PageHero eyebrow={t("nav.compare")} title={t("compare.title")} lead={t("compare.lead")} />

      <Reveal>
        <Card elevation="low">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void load(input);
            }}
            style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}
          >
            <label style={{ flex: 1, minWidth: 240 }}>
              <span className="sr-only">Run IDs</span>
              <input id="compare-ids" className="input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="12, 7" aria-label="Run IDs" />
            </label>
            <Button label={loading ? t("common.loading") : t("compare.load")} variant="primary" size="lg" type="submit" isLoading={loading} isDisabled={loading} />
          </form>
        </Card>
      </Reveal>

      <ErrorBanner message={error} />
      {loading && rows.length === 0 ? <LoadingRows count={3} /> : null}

      {rows.length > 0 ? (
        <Reveal>
          <section className="glass" style={{ padding: 22, marginTop: 20, overflowX: "auto" }}>
            <table className="cv-table" style={{ minWidth: 720 }}>
              <thead>
                <tr>
                  <th>Run</th>
                  <th>{t("dashboard.risk")}</th>
                  <th>95% CI</th>
                  <th>{t("compare.delta")}</th>
                  <th>{t("dashboard.band")}</th>
                  <th>{t("dashboard.coverage")}</th>
                  {platforms.map((p) => (
                    <th key={p}>{p}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.run_id}>
                    <td>
                      <Link href={`/analyze/${row.run_id}`} style={{ color: "var(--cv-gold-2)", fontWeight: 700 }}>#{row.run_id}</Link>{" "}
                      <span className="muted">{row.input_value}</span>
                    </td>
                    <td>
                      {row.risk_overall != null ? (
                        <strong className="gold-text" style={{ fontSize: 17 }}>{row.risk_overall}</strong>
                      ) : "—"}
                    </td>
                    <td>
                      {row.ci_low != null && row.ci_high != null ? (
                        <span>
                          {row.ci_low}–{row.ci_high}
                          <span
                            style={{ display: "inline-block", verticalAlign: "middle", marginLeft: 10, width: 96, height: 6, background: "rgba(255,255,255,0.12)", borderRadius: 999, position: "relative" }}
                            aria-label={`CI ${row.ci_low} to ${row.ci_high}`}
                          >
                            <span
                              style={{
                                position: "absolute",
                                left: `${Math.max(0, Math.min(100, row.ci_low))}%`,
                                width: `${Math.max(2, Math.min(100, row.ci_high) - Math.max(0, Math.min(100, row.ci_low)))}%`,
                                top: 0, height: "100%",
                                background: "linear-gradient(90deg,var(--cv-gold),var(--cv-gold-2))",
                                borderRadius: 999, boxShadow: "0 0 10px rgba(232,182,74,.5)",
                              }}
                            />
                          </span>
                        </span>
                      ) : "—"}
                    </td>
                    <td>
                      {row.delta_vs_first != null ? (
                        <Badge
                          variant={row.delta_vs_first > 0 ? "error" : row.delta_vs_first < 0 ? "success" : "neutral"}
                          label={row.delta_vs_first > 0 ? `+${row.delta_vs_first}` : String(row.delta_vs_first)}
                        />
                      ) : "—"}
                    </td>
                    <td>{row.band ? <Badge variant={bandVariant(row.band)} label={row.band} /> : "—"}</td>
                    <td>{row.coverage_status ?? "—"}</td>
                    {platforms.map((p) => (
                      <td key={p}>{row.platforms?.[p] ?? "—"}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </Reveal>
      ) : null}
    </main>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<main className="container cv-main"><p className="muted">Loading…</p></main>}>
      <CompareView />
    </Suspense>
  );
}
