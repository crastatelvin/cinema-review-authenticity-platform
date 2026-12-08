"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { listRuns } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type RunRow = {
  run_id: number;
  status: string;
  input_type: string;
  input_value: string;
  risk_overall: number | null;
  band: string | null;
  coverage_status: string | null;
  created_at: string | null;
};

export default function DashboardPage() {
  const { t } = useI18n();
  const [runs, setRuns] = useState<RunRow[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [offset, setOffset] = useState(0);
  const LIMIT = 20;

  async function load(nextOffset: number) {
    try {
      setLoading(true);
      setError("");
      const data = await listRuns(LIMIT, nextOffset);
      setRuns(data.runs ?? []);
      setTotal(data.total ?? 0);
      setOffset(nextOffset);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="container" style={{ padding: "28px 0 64px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <h1 style={{ margin: 0 }}>{t("dashboard.title")}</h1>
        <Link className="btn btn-primary" href="/app/new">{t("dashboard.new_run")}</Link>
      </div>

      {error ? <p className="error-text">{error}</p> : null}
      {loading ? <p className="muted">{t("common.loading")}</p> : null}

      {!loading && runs.length === 0 && !error ? (
        <section className="panel" style={{ padding: 18, marginTop: 18 }}>
          <p className="muted" style={{ margin: 0 }}>{t("dashboard.empty")}</p>
        </section>
      ) : null}

      {runs.length > 0 ? (
        <section className="panel" style={{ padding: 18, marginTop: 18, overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 640 }}>
            <thead>
              <tr>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>ID</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>Input</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.risk")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.band")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.coverage")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }}>{t("dashboard.created")}</th>
                <th style={{ textAlign: "left", padding: "8px 6px" }} />
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.run_id} style={{ borderTop: "1px solid var(--border)" }}>
                  <td style={{ padding: "10px 6px" }}>{run.run_id}</td>
                  <td style={{ padding: "10px 6px", maxWidth: 340, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={run.input_value}>
                    {run.input_value} <span className="muted">({run.status})</span>
                  </td>
                  <td style={{ padding: "10px 6px" }}>{run.risk_overall ?? "—"}</td>
                  <td style={{ padding: "10px 6px" }}>{run.band ?? "—"}</td>
                  <td style={{ padding: "10px 6px" }}>{run.coverage_status ?? "—"}</td>
                  <td style={{ padding: "10px 6px" }}>{run.created_at ? new Date(run.created_at).toLocaleString() : "—"}</td>
                  <td style={{ padding: "10px 6px" }}>
                    <Link className="btn btn-secondary" href={`/analyze/${run.run_id}`}>{t("dashboard.view")}</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div style={{ display: "flex", gap: 10, marginTop: 14 }}>
            <button type="button" className="btn" disabled={offset === 0 || loading} onClick={() => void load(Math.max(0, offset - LIMIT))}>←</button>
            <span className="muted">{offset + 1}–{Math.min(offset + LIMIT, total)} / {total}</span>
            <button type="button" className="btn" disabled={offset + LIMIT >= total || loading} onClick={() => void load(offset + LIMIT)}>→</button>
          </div>
        </section>
      ) : null}
    </main>
  );
}
