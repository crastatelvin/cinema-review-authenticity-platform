"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { ErrorBanner, LoadingRows } from "../../../components/ui";
import { AnimatedBar, Reveal } from "../../../lib/motion";

interface Snapshot {
  run_id: number;
  input_value: string;
  risk_overall: number | null;
  band: string | null;
  ci_low: number | null;
  ci_high: number | null;
  coverage: { status: string } | null;
  n_reviews: number | null;
  platforms: Record<string, { risk: number | null; band: string | null; n: number }>;
}

function bandVariant(band: string | null): "error" | "warning" | "success" | "neutral" {
  if (band === "high" || band === "critical") return "error";
  if (band === "elevated" || band === "moderate") return "warning";
  if (band === "low") return "success";
  return "neutral";
}

export default function PublicReportPage() {
  const params = useParams<{ token: string }>();
  const token = String(params.token ?? "");
  const [report, setReport] = useState<any | null>(null);
  const [error, setError] = useState("");
  const [requesterType, setRequesterType] = useState("distributor");
  const [contact, setContact] = useState("");
  const [claim, setClaim] = useState("");
  const [filed, setFiled] = useState(false);

  useEffect(() => {
    fetch(`/api/backend/api/v1/public/reports/${token}`)
      .then(async (res) => {
        if (!res.ok) throw new Error("This report link is invalid, expired, or revoked.");
        return res.json();
      })
      .then(setReport)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load report"));
  }, [token]);

  async function fileCorrection(event: React.FormEvent) {
    event.preventDefault();
    const res = await fetch(
      `/api/backend/api/v1/reports/${report.report_id}/corrections?token=${encodeURIComponent(token)}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ requester_type: requesterType, requester_contact: contact, claim }),
      },
    );
    if (res.ok) setFiled(true);
    else setError("Could not file the correction. Please try again.");
  }

  if (error) {
    return (
      <main className="container cv-main" style={{ maxWidth: 760 }}>
        <h1>Report unavailable</h1>
        <ErrorBanner message={error} />
      </main>
    );
  }
  if (!report) {
    return (
      <main className="container cv-main" style={{ maxWidth: 760 }}>
        <p className="muted">Loading report…</p>
        <LoadingRows count={3} />
      </main>
    );
  }
  const snap = report.snapshot as Snapshot;
  return (
    <main className="container cv-main" style={{ maxWidth: 880 }}>
      <Reveal>
        <div className="aurora glass gold-ring" style={{ padding: "38px 26px", textAlign: "center", marginBottom: 20 }}>
          <div style={{ position: "relative", zIndex: 1 }}>
            <div className="eyebrow" style={{ marginBottom: 10 }}>Public Report · v{report.version}</div>
            <h1 style={{ margin: "0 0 10px", fontSize: "clamp(26px,4vw,42px)", wordBreak: "break-word" }}>{snap.input_value}</h1>
            <p className="muted" style={{ margin: 0 }}>
              Version {report.version} · methodology v1.0 · coverage {snap.coverage?.status ?? "unknown"} ·
              reviews {snap.n_reviews ?? "—"}
            </p>
          </div>
        </div>
      </Reveal>

      <Reveal>
        <section className="glass" style={{ padding: 26, textAlign: "center" }}>
          <div className="eyebrow" style={{ marginBottom: 10 }}>Coordination risk</div>
          <div style={{ fontSize: "clamp(40px,6vw,64px)", fontWeight: 800, lineHeight: 1 }}>
            {snap.risk_overall != null ? <span className="gold-text">{snap.risk_overall}</span> : "—"}
          </div>
          {snap.risk_overall == null ? (
            <h2 style={{ margin: "8px 0 0", fontSize: 20 }}>insufficient coverage</h2>
          ) : null}
          <div style={{ marginTop: 14, display: "flex", gap: 8, justifyContent: "center", flexWrap: "wrap" }}>
            <Badge variant={bandVariant(snap.band)} label={`Band: ${snap.band ?? "—"}`} />
            {snap.ci_low != null && snap.ci_high != null ? (
              <Badge variant="info" label={`95% CI ${snap.ci_low}–${snap.ci_high}`} />
            ) : null}
          </div>
          {snap.risk_overall != null ? (
            <div style={{ maxWidth: 420, margin: "18px auto 0" }}>
              <AnimatedBar percent={snap.risk_overall} color={snap.risk_overall >= 65 ? "var(--bad)" : "var(--cv-gold)"} height={10} />
            </div>
          ) : null}
          <p className="muted" style={{ marginTop: 16, marginBottom: 0 }}>
            A risk signal with evidence, not a verdict. Methodology: /methodology
          </p>
        </section>
      </Reveal>

      <Reveal delayClass="reveal-d1">
        <section className="glass" style={{ padding: 26, marginTop: 16 }}>
          <h3 style={{ marginTop: 0 }}>Per-platform risk</h3>
          <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 10 }}>
            {Object.entries(snap.platforms ?? {}).map(([platform, data]) => (
              <li key={platform} className="glass lift" style={{ padding: "13px 16px", display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                <strong>{platform}</strong>
                <span className="gold-text" style={{ fontWeight: 750 }}>{data.risk ?? "—"}</span>
                <Badge variant={bandVariant(data.band)} label={data.band ?? "unscored"} />
                <span className="muted" style={{ marginLeft: "auto" }}>n={data.n}</span>
              </li>
            ))}
          </ul>
        </section>
      </Reveal>

      <Reveal delayClass="reveal-d2">
        <section className="glass" style={{ padding: 26, marginTop: 16 }}>
          <h3 style={{ marginTop: 0 }}>Request a correction</h3>
          <p className="muted" style={{ marginTop: 0 }}>Right of reply: tell us what should be corrected, and why.</p>
          {filed ? (
            <p style={{ color: "var(--good)" }}>Correction filed. We acknowledge within 2 business days and decide within 10.</p>
          ) : (
            <form onSubmit={fileCorrection} style={{ display: "grid", gap: 14, maxWidth: 560 }}>
              <label className="muted">
                I am a{" "}
                <select value={requesterType} onChange={(e) => setRequesterType(e.target.value)} className="input" style={{ width: "auto", display: "inline-block" }}>
                  <option value="distributor">distributor</option>
                  <option value="platform">platform</option>
                  <option value="researcher">researcher</option>
                  <option value="other">other</option>
                </select>
              </label>
              <TextInput label="Contact email" type="email" value={contact} onChange={(v) => setContact(v)} placeholder="Contact email" width="100%" isRequired />
              <label className="muted">
                What should be corrected, and why?
                <textarea className="input" placeholder="What should be corrected, and why?" value={claim} onChange={(e) => setClaim(e.target.value)} required rows={4} style={{ marginTop: 6 }} />
              </label>
              <div><Button label="File correction" variant="primary" size="lg" type="submit" /></div>
            </form>
          )}
        </section>
      </Reveal>
    </main>
  );
}
