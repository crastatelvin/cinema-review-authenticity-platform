"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

const ACTIONS = [
  { label: "Home", hint: "Marketing page", href: "/" },
  { label: "Dashboard", hint: "Your runs", href: "/app" },
  { label: "New analysis", hint: "Resolve · plan · launch", href: "/app/new" },
  { label: "Compare runs", hint: "Multi-run diff with CIs", href: "/app/compare" },
  { label: "Settings & API keys", hint: "Orgs, keys, plan", href: "/app/settings" },
  { label: "AI Explanation Chat", hint: "Ask about a run", href: "/chat" },
  { label: "Methodology", hint: "Signals S1–S12", href: "/methodology" },
  { label: "Benchmark", hint: "Published metrics", href: "/benchmark" },
  { label: "System status", hint: "Live components", href: "/status" },
  { label: "Sign in", hint: "Magic link", href: "/login" },
];

export default function CommandPalette() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const router = useRouter();

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((prev) => !prev);
        setActive(0);
      }
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    // Header ⌘K button dispatches this event (clickable palette trigger).
    const onOpen = () => { setOpen(true); setActive(0); };
    window.addEventListener("cineverity:open-command-palette", onOpen);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("cineverity:open-command-palette", onOpen);
    };
  }, []);

  if (!open) return null;
  const filtered = ACTIONS.filter((a) => a.label.toLowerCase().includes(query.toLowerCase()));
  const clampedActive = Math.min(active, Math.max(0, filtered.length - 1));

  function go(index: number) {
    const action = filtered[index];
    if (!action) return;
    setOpen(false);
    setQuery("");
    router.push(action.href);
  }

  return (
    <div
      role="dialog"
      aria-label="Command palette"
      style={{
        position: "fixed", inset: 0, background: "rgba(4,6,10,0.72)", zIndex: 80,
        display: "flex", alignItems: "flex-start", justifyContent: "center", paddingTop: "12vh",
        backdropFilter: "blur(6px)",
      }}
      onClick={() => setOpen(false)}
    >
      <div
        className="glass gold-ring"
        style={{ width: "min(560px, 92vw)", padding: 16, animation: "cv-page-in .35s cubic-bezier(.22,.9,.32,1) both" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="eyebrow" style={{ marginBottom: 10 }}>Jump to</div>
        <input
          autoFocus
          className="input"
          placeholder="Type a command…"
          value={query}
          onChange={(e) => { setQuery(e.target.value); setActive(0); }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, filtered.length - 1)); }
            if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
            if (e.key === "Enter") { e.preventDefault(); go(clampedActive); }
          }}
          aria-label="Command search"
        />
        <ul style={{ listStyle: "none", margin: "12px 0 0", padding: 0, display: "grid", gap: 4 }}>
          {filtered.map((action, i) => (
            <li key={action.href}>
              <button
                type="button"
                className={i === clampedActive ? "btn btn-primary" : "btn"}
                style={{ width: "100%", textAlign: "left", display: "flex", justifyContent: "space-between", gap: 12 }}
                onMouseEnter={() => setActive(i)}
                onClick={() => go(i)}
              >
                <span>{action.label}</span>
                <span className={i === clampedActive ? "" : "muted"} style={{ fontSize: 12 }}>{action.hint}</span>
              </button>
            </li>
          ))}
          {filtered.length === 0 ? <li className="muted" style={{ padding: 8 }}>No matching commands.</li> : null}
        </ul>
        <div className="muted" style={{ fontSize: 11.5, marginTop: 12 }}>
          ↑↓ navigate · ↵ open · esc close
        </div>
      </div>
    </div>
  );
}
