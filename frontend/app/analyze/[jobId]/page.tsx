"use client";

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { Spinner } from "@astryxdesign/core/Spinner";
import { getAnalysis, getRun } from "../../../lib/api";
import { useRunEvents } from "../../../lib/useRunEvents";
import AnalysisDashboard from "../../../components/AnalysisDashboard";
import ReviewExplorer from "../../../components/ReviewExplorer";
import RunDashboard, { type V2Run } from "../../../components/RunDashboard";
import { ErrorBanner } from "../../../components/ui";

export default function AnalyzePage() {
  const { jobId: jobIdParam } = useParams<{ jobId: string }>();
  const jobId = String(jobIdParam ?? "");
  const [status, setStatus] = useState("loading");
  const [result, setResult] = useState<any | null>(null);
  const [v2Run, setV2Run] = useState<V2Run | null>(null);
  const [error, setError] = useState("");
  const tickRef = useRef<(() => Promise<void>) | null>(null);

  // P1-24: SSE pushes terminal events immediately (target <1s);
  // the poll below remains as a fallback if the stream drops.
  const { connected } = useRunEvents(jobId, {
    onEvent: (message) => {
      if (message.event === "run.completed" || message.event === "run.failed") {
        void tickRef.current?.();
      }
    },
  });

  useEffect(() => {
    let stopped = false;
    const tick = async () => {
      try {
        // v2 runs first (P1-25); legacy jobs fall through to getAnalysis.
        const run = await getRun(jobId).catch(() => null);
        if (stopped) return;
        if (run) {
          setV2Run(run);
          setStatus(run.status);
          if (run.status === "completed" || run.status === "failed") return;
        } else {
          const response = await getAnalysis(jobId);
          if (stopped) return;
          setStatus(response.status);
          if (response.status === "completed") {
            setResult(response.result);
            return;
          }
          if (response.status === "failed") {
            setError(response.error_message ?? "Analysis failed");
            return;
          }
        }
      } catch (err) {
        if (!stopped) setError(err instanceof Error ? err.message : "Failed to fetch status");
      }
      if (!stopped) setTimeout(tick, 2500);
    };
    tickRef.current = tick;
    tick();
    return () => {
      stopped = true;
    };
  }, [jobId]);

  if (v2Run) {
    return (
      <>
        <RunDashboard run={v2Run} />
        <div className="container">
          {v2Run.status === "completed" ? <ReviewExplorer runId={v2Run.run_id} /> : null}
        </div>
      </>
    );
  }

  if (result) return <AnalysisDashboard data={result} />;

  return (
    <main className="container cv-main">
      <section className="aurora glass gold-ring" style={{ padding: 34, textAlign: "center" }}>
        <div style={{ position: "relative", zIndex: 1, display: "grid", justifyItems: "center", gap: 14 }}>
          <div className="eyebrow">Analysis in progress</div>
          <h2 style={{ margin: 0, fontSize: "clamp(24px,3.4vw,38px)" }}>Analysis Job #{jobId}</h2>
          <Spinner size="xl" label={connected ? "Live updates connected" : undefined} />
          <p className="muted" style={{ margin: 0 }}>Status: {status}{connected ? " · live" : ""}</p>
          {!error && status !== "completed" ? (
            <p className="muted" style={{ margin: 0 }}>Running dynamic checks. This page auto-refreshes until results are ready.</p>
          ) : null}
        </div>
      </section>
      <ErrorBanner message={error} />
    </main>
  );
}
