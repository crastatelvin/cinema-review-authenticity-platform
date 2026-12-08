"use client";

import { useEffect, useState } from "react";
import { Badge } from "@astryxdesign/core/Badge";
import { PageHero, LoadingRows } from "../../components/ui";
import { Reveal } from "../../lib/motion";

interface StatusBody {
  status: string;
  components: Record<string, string>;
}

function stateVariant(state: string): "success" | "error" | "warning" {
  if (state === "ok") return "success";
  if (state === "down") return "error";
  return "warning";
}

export default function StatusPage() {
  const [data, setData] = useState<StatusBody | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    const load = async () => {
      try {
        const res = await fetch("/api/backend/api/v1/status", { cache: "no-store" });
        if (!res.ok) throw new Error(`status ${res.status}`);
        const body = await res.json();
        if (live) setData(body);
      } catch {
        if (live) setError("Could not reach the status endpoint.");
      }
    };
    load();
    const id = setInterval(load, 30000);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, []);

  return (
    <main className="container cv-main" style={{ maxWidth: 860 }}>
      <PageHero
        eyebrow="System Status"
        title="System status"
        lead={
          data
            ? `Overall: ${data.status}`
            : error || "Checking…"
        }
      />
      {error ? <p className="muted">{error}</p> : null}
      {data ? (
        <Reveal>
          <section className="glass gold-ring" style={{ padding: 26 }}>
            <p style={{ marginTop: 0, fontSize: 18 }}>
              Overall: <strong className={data.status === "ok" ? "gold-text" : undefined}>{data.status}</strong>
            </p>
            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 12 }}>
              {Object.entries(data.components).map(([name, state]) => (
                <li key={name} className="glass lift" style={{ padding: "15px 18px", display: "flex", alignItems: "center", gap: 14 }}>
                  <span
                    className="pulse-dot"
                    aria-hidden
                    style={{
                      color: state === "ok" ? "var(--good)" : state === "down" ? "var(--bad)" : "var(--warn)",
                      background: state === "ok" ? "var(--good)" : state === "down" ? "var(--bad)" : "var(--warn)",
                    }}
                  />
                  <span style={{ fontWeight: 650, textTransform: "capitalize" }}>{name}</span>
                  <span style={{ marginLeft: "auto" }}>
                    <Badge variant={stateVariant(state)} label={state} />
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </Reveal>
      ) : !error ? (
        <LoadingRows count={3} />
      ) : null}
      <p className="muted" style={{ marginTop: 18, textAlign: "center" }}>
        Incident communication template: docs/status-incident-template.md in the repository.
      </p>
    </main>
  );
}
