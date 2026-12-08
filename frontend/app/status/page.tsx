"use client";

import { useEffect, useState } from "react";

interface StatusBody {
  status: string;
  components: Record<string, string>;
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
    <main className="container" style={{ padding: "36px 0 64px" }}>
      <h1>System status</h1>
      {error ? <p className="muted">{error}</p> : null}
      {data ? (
        <section className="panel" style={{ padding: 18 }}>
          <p>
            Overall: <strong>{data.status}</strong>
          </p>
          <ul>
            {Object.entries(data.components).map(([name, state]) => (
              <li key={name} className="muted">
                {name}: {state}
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <p className="muted">Checking…</p>
      )}
      <p className="muted" style={{ marginTop: 16 }}>
        Incident communication template: docs/status-incident-template.md in the repository.
      </p>
    </main>
  );
}
