"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

const ACTIONS = [
  { label: "Home", href: "/" },
  { label: "Dashboard", href: "/app" },
  { label: "New analysis", href: "/app/new" },
  { label: "Compare runs", href: "/app/compare" },
  { label: "Settings & API keys", href: "/app/settings" },
  { label: "Methodology", href: "/methodology" },
  { label: "Benchmark", href: "/benchmark" },
  { label: "System status", href: "/status" },
  { label: "Sign in", href: "/login" },
];

export default function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const router = useRouter();

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((prev) => !prev);
      }
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (!open) return null;
  const filtered = ACTIONS.filter((a) => a.label.toLowerCase().includes(query.toLowerCase()));

  return (
    <div
      role="dialog"
      aria-label="Command palette"
      style={{
        position: "fixed", inset: 0, background: "rgba(4,6,16,0.7)", zIndex: 50,
        display: "flex", alignItems: "flex-start", justifyContent: "center", paddingTop: "12vh",
      }}
      onClick={() => setOpen(false)}
    >
      <div className="panel" style={{ width: "min(520px, 92vw)", padding: 16 }} onClick={(e) => e.stopPropagation()}>
        <input
          autoFocus
          className="input"
          placeholder="Type a command…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Command search"
        />
        <ul style={{ listStyle: "none", margin: "12px 0 0", padding: 0 }}>
          {filtered.map((action) => (
            <li key={action.href}>
              <button
                className="btn"
                style={{ width: "100%", textAlign: "left", marginTop: 6 }}
                onClick={() => {
                  setOpen(false);
                  router.push(action.href);
                }}
              >
                {action.label}
              </button>
            </li>
          ))}
          {filtered.length === 0 ? <li className="muted">No matching commands.</li> : null}
        </ul>
      </div>
    </div>
  );
}
