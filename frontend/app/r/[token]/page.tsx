"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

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
      <main className="container" style={{ padding: "36px 0 64px" }}>
        <h1>Report unavailable</h1>
        <p className="muted">{error}</p>
      </main>
    );
  }
  if (!report) {
    return (
      <main className="container" style={{ padding: "36px 0 64px" }}>
        <p className="muted">Loading report…</p>
      </main>
    );
  }
  const snap = report.snapshot as Snapshot;
  return (
    <main className="container" style={{ padding: "36px 0 64px" }}>
      <h1>Cineverity report — {snap.input_value}</h1>
      <p className="muted">
        Version {report.version} · methodology v1.0 · coverage {snap.coverage?.status ?? "unknown"} ·
        reviews {snap.n_reviews ?? "—"}
      </p>
      <section className="panel" style={{ padding: 18, marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>Coordination risk: {snap.risk_overall ?? "insufficient coverage"}</h2>
        <p className="muted">
          Band: {snap.band ?? "—"}
          {snap.ci_low != null && snap.ci_high != null ? ` · 95% CI ${snap.ci_low}–${snap.ci_high}` : ""}
        </p>
        <p className="muted">A risk signal with evidence, not a verdict. Methodology: /methodology</p>
      </section>
      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h3 style={{ marginTop: 0 }}>Per-platform risk</h3>
        <ul>
          {Object.entries(snap.platforms ?? {}).map(([platform, data]) => (
            <li key={platform} className="muted">
              {platform}: {data.risk ?? "—"} ({data.band ?? "unscored"}) · n={data.n}
            </li>
          ))}
        </ul>
      </section>
      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h3 style={{ marginTop: 0 }}>Request a correction</h3>
        {filed ? (
          <p>Correction filed. We acknowledge within 2 business days and decide within 10.</p>
        ) : (
          <form onSubmit={fileCorrection} style={{ display: "grid", gap: 10, maxWidth: 520 }}>
            <label className="muted">
              I am a{" "}
              <select value={requesterType} onChange={(e) => setRequesterType(e.target.value)}>
                <option value="distributor">distributor</option>
                <option value="platform">platform</option>
                <option value="researcher">researcher</option>
                <option value="other">other</option>
              </select>
            </label>
            <input className="input" placeholder="Contact email" value={contact} onChange={(e) => setContact(e.target.value)} required />
            <textarea className="input" placeholder="What should be corrected, and why?" value={claim} onChange={(e) => setClaim(e.target.value)} required rows={4} />
            <button className="btn btn-primary" type="submit">File correction</button>
          </form>
        )}
      </section>
    </main>
  );
}
