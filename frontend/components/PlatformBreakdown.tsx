import { AnimatedBar } from "../lib/motion";

export default function PlatformBreakdown({ platforms }: { platforms: Array<{ platform: string; score: number }> }) {
  return (
    <section className="glass lift" style={{ padding: 22 }}>
      <h2 style={{ marginTop: 0 }}>Platform Breakdown</h2>
      <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 12 }}>
        {platforms.map((p) => (
          <li key={p.platform} className="glass lift" style={{ padding: "14px 16px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
              <span style={{ fontWeight: 650 }}>{p.platform}</span>
              <strong className="gold-text">{p.score.toFixed(1)}</strong>
            </div>
            <AnimatedBar percent={p.score} color="var(--cv-gold)" />
          </li>
        ))}
      </ul>
    </section>
  );
}
