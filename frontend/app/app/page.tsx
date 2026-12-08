"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Table, pixel } from "@astryxdesign/core/Table";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { listRuns } from "../../lib/api";
import { useI18n } from "../../lib/i18n";
import { ErrorBanner, LoadingRows } from "../../components/ui";
import { Reveal } from "../../lib/motion";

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

function bandVariant(band: string | null): "error" | "warning" | "success" | "neutral" {
  if (band === "high" || band === "critical") return "error";
  if (band === "elevated" || band === "moderate") return "warning";
  if (band === "low") return "success";
  return "neutral";
}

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
    <main className="container cv-main">
      <Reveal>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", gap: 16, flexWrap: "wrap", marginBottom: 8 }}>
          <div>
            <div className="eyebrow">{t("nav.dashboard")}</div>
            <h1 style={{ margin: "10px 0 0", fontSize: "clamp(30px,4.4vw,46px)" }}>{t("dashboard.title")}</h1>
          </div>
          <Link href="/app/new">
            <Button label={t("dashboard.new_run")} variant="primary" size="lg" />
          </Link>
        </div>
      </Reveal>

      <ErrorBanner message={error} />
      {loading ? <LoadingRows count={4} /> : null}

      {!loading && runs.length === 0 && !error ? (
        <div className="glass gold-ring" style={{ padding: 36, textAlign: "center", marginTop: 20 }}>
          <div className="gold-text" style={{ fontSize: 34, fontWeight: 800 }}>◆</div>
          <p className="muted" style={{ margin: "10px 0 18px" }}>{t("dashboard.empty")}</p>
          <Link href="/app/new">
            <Button label={t("dashboard.new_run")} variant="primary" />
          </Link>
        </div>
      ) : null}

      {runs.length > 0 ? (
        <Reveal>
          <section className="glass" style={{ padding: 20, marginTop: 20, overflowX: "auto" }}>
            <Table<RunRow>
              data={runs}
              idKey="run_id"
              density="balanced"
              hasHover
              columns={[
                { key: "run_id", header: "ID", width: pixel(48) },
                {
                  key: "input_value",
                  header: "Input",
                  width: pixel(360),
                  renderCell: (run: RunRow) => (
                    <Link href={`/analyze/${run.run_id}`} style={{ color: "inherit", fontWeight: 600 }}>
                      {run.input_value}
                    </Link>
                  ),
                },
                { key: "status", header: "Status", width: pixel(118), renderCell: (run: RunRow) => <Badge variant={run.status === "completed" ? "success" : run.status === "failed" ? "error" : "info"} label={run.status} /> },
                {
                  key: "risk_overall",
                  header: t("dashboard.risk"), width: pixel(64),
                  renderCell: (run: RunRow) =>
                    run.risk_overall != null ? <strong className="gold-text">{run.risk_overall !== 0 && Math.abs(run.risk_overall) < 1 ? run.risk_overall.toFixed(2) : Math.round(run.risk_overall)}</strong> : "—",
                },
                { key: "band", header: t("dashboard.band"), width: pixel(118), renderCell: (run: RunRow) => (run.band ? <Badge variant={bandVariant(run.band)} label={run.band} /> : "—") },
                { key: "coverage_status", header: t("dashboard.coverage"), width: pixel(120), renderCell: (run: RunRow) => run.coverage_status ?? "—" },
                { key: "created_at", header: t("dashboard.created"), width: pixel(158), renderCell: (run: RunRow) => (run.created_at ? new Date(run.created_at).toLocaleString() : "—") },
                {
                  key: "view",
                  header: "", width: pixel(86),
                  renderCell: (run: RunRow) => (
                    <Link href={`/analyze/${run.run_id}`}>
                      <Button label={t("dashboard.view")} variant="secondary" size="sm" />
                    </Link>
                  ),
                },
              ]}
            />
            <div style={{ display: "flex", gap: 12, alignItems: "center", marginTop: 16 }}>
              <Button label="←" variant="secondary" size="sm" isDisabled={offset === 0 || loading} onClick={() => void load(Math.max(0, offset - LIMIT))} />
              <span className="muted" style={{ fontSize: 13 }}>{offset + 1}–{Math.min(offset + LIMIT, total)} / {total}</span>
              <Button label="→" variant="secondary" size="sm" isDisabled={offset + LIMIT >= total || loading} onClick={() => void load(offset + LIMIT)} />
            </div>
          </section>
        </Reveal>
      ) : null}
    </main>
  );
}
