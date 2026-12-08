"use client";

import { useEffect, useState } from "react";

/** Animated semicircular gauge ring for a 0–100 score. */
function GaugeRing({ value, size = 150, stroke = 11 }: { value: number; size?: number; stroke?: number }) {
  const [fill, setFill] = useState(0);
  useEffect(() => {
    const raf = requestAnimationFrame(() => setFill(Math.max(0, Math.min(100, value))));
    return () => cancelAnimationFrame(raf);
  }, [value]);
  const r = (size - stroke) / 2;
  const circumference = 2 * Math.PI * r;
  const half = circumference / 2;
  const tone = value >= 65 ? "var(--bad)" : value >= 40 ? "var(--warn)" : value >= 20 ? "var(--info)" : "var(--good)";
  return (
    <svg width={size} height={size / 2 + stroke} viewBox={`0 0 ${size} ${size / 2 + stroke}`} aria-hidden>
      <path
        d={`M ${stroke} ${size / 2} A ${r} ${r} 0 0 1 ${size - stroke} ${size / 2}`}
        fill="none" stroke="rgba(255,255,255,.09)" strokeWidth={stroke} strokeLinecap="round"
      />
      <path
        d={`M ${stroke} ${size / 2} A ${r} ${r} 0 0 1 ${size - stroke} ${size / 2}`}
        fill="none" stroke={tone} strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={`${half} ${circumference}`}
        strokeDashoffset={half - (half * fill) / 100}
        style={{ transition: "stroke-dashoffset 1.4s cubic-bezier(.22,.9,.32,1)", filter: `drop-shadow(0 0 8px ${tone}66)` }}
      />
    </svg>
  );
}

export default function AuthenticityScore({ score }: { score: number }) {
  const tone = score >= 75 ? "var(--good)" : score >= 50 ? "#8fb8ff" : "var(--bad)";
  return (
    <section className="glass gold-ring lift" style={{ padding: 22, textAlign: "center" }}>
      <div className="eyebrow" style={{ marginBottom: 10 }}>Authenticity Score</div>
      <GaugeRing value={score} />
      <div style={{ fontSize: 44, fontWeight: 800, marginTop: -44, color: tone, textShadow: `0 0 26px ${tone}` }}>
        {score.toFixed(1)}
      </div>
      <p className="muted" style={{ margin: "6px 0 0" }}>
        Higher means review patterns look more genuine.
      </p>
    </section>
  );
}
