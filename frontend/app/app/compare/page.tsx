"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { compareRuns } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";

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
    <main className="container" style={{ padding: "28px 0 64px" }}>
      <h1>{t("compare.title")}</h1>
      <p className="muted">{t("compare.lead")}</p>
      <form
        className="search-bar"
        style={{ width: "100%", maxWidth: 640 }}
        onSubmit={(e) => {
          e.preventDefault();
          void load(input);
        }}
      >
        <label htmlFor="compare-ids" className="sr-only">Run IDs</label>
        <input id="compare-ids" className="input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="12, 7" />
        <button className="btn btn-primary" type="submit" disabled={loading}>{loading ? t("common.loading") : t("compare.load")}</button>
      </form>

      {error ? <p className="error-text">{error}</p> : null}

      {rows.length > 0 ? (
        <section className="panel" style={{ padding: 18, marginTop: 18, overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 720 }}>
            <thead>
              <tr>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>Run</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.risk")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>95% CI</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("compare.delta")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.band")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.coverage")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }} />
                {platforms.map((p) => (
                  <th key={p} style={{ textAlign: "left", padding: "8px 6px" }}>{p}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.run_id} style={{ borderTop: "1px solid var(--border)" }}>
                  <td style={{ padding: "10px 6px" }}>
                    <Link href={`/analyze/${row.run_id}`}>#{row.run_id}</Link>{" "}
                    <span className="muted">{row.input_value}</span>
                  </td>
                  <td style={{ padding: "10px 6px" }}>{row.risk_overall ?? "—"}</td>
                  <td style={{ padding: "10px 6px" }}>
                    {row.ci_low != null && row.ci_high != null ? (
                      <span>
                        {row.ci_low}–{row.ci_high}
                        <span style={{ display: "inline-block", verticalAlign: "middle", marginLeft: 8, width: 90, height: 6, background: "rgba(255,255,255,0.12)", borderRadius: 999, position: "relative" }} aria-label={`CI ${row.ci_low} to ${row.ci_high}`}>
                          <span style={{ position: "absolute", left: `${Math.max(0, Math.min(100, row.ci_low))}%`, width: `${Math.max(2, Math.min(100, row.ci_high) - Math.max(0, Math.min(100, row.ci_low)))}%`, top: 0, height: "100%", background: "var(--accent-2)", borderRadius: 999 }} />
                        </span>
                      </span>
                    ) : "—"}
                  </td>
                  <td style={{ padding: "10px 6px" }}>{row.delta_vs_first != null ? (row.delta_vs_first > 0 ? `+${row.delta_vs_first}` : row.delta_vs_first) : "—"}</td>
                  <td style={{ padding: "10px 6px" }}>{row.band ?? "—"}</td>
                  <td style={{ padding: "10px 6px" }}>{row.coverage_status ?? "—"}</td>
                  <td style={{ padding: "10px 6px" }} />
                  {platforms.map((p) => (
                    <td key={p} style={{ padding: "10px 6px" }}>{row.platforms?.[p] ?? "—"}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}
    </main>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<main className="container" style={{ padding: "28px 0" }}><p className="muted">Loading…</p></main>}>
      <CompareView />
    </Suspense>
  );
}
