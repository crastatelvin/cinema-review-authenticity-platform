import AuthenticityScore from "./AuthenticityScore";
import PlatformBreakdown from "./PlatformBreakdown";
import FlaggedReviewList from "./FlaggedReviewList";
import { PageHero } from "./ui";
import { Reveal } from "../lib/motion";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid
} from "recharts";

export default function AnalysisDashboard({ data }: { data: any }) {
  return (
    <main className="container cv-main">
      <PageHero
        eyebrow="Live Analysis"
        title="Analysis Dashboard"
        lead="Final score and per-platform signal distribution from the latest completed job."
      />

      <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
        <Reveal><AuthenticityScore score={data.authenticity_score} /></Reveal>
        <Reveal delayClass="reveal-d1"><PlatformBreakdown platforms={data.platforms} /></Reveal>
      </div>

      <Reveal>
        <section className="glass" style={{ marginTop: 16, padding: 22 }}>
          <h3 style={{ marginTop: 0 }}>Platform Score Chart</h3>
          {data.platforms?.length ? (
            <div style={{ width: "100%", height: 290 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.platforms}>
                  {/* defs must precede the Bar that references url(#scoreGradient) (P0-11) */}
                  <defs>
                    <linearGradient id="scoreGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f6d488" stopOpacity={1} />
                      <stop offset="95%" stopColor="#b9822e" stopOpacity={0.75} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.10)" />
                  <XAxis dataKey="platform" stroke="#aab5d6" />
                  <YAxis domain={[0, 100]} stroke="#aab5d6" />
                  <Tooltip
                    contentStyle={{
                      background: "#0d1117",
                      border: "1px solid rgba(232,182,74,0.35)",
                      borderRadius: 12,
                      color: "#eef1f6",
                    }}
                  />
                  <Bar dataKey="score" fill="url(#scoreGradient)" radius={[8, 8, 0, 0]} animationDuration={1200} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="muted">No per-platform scores were produced for this run.</p>
          )}
        </section>
      </Reveal>

      <FlaggedReviewList />
    </main>
  );
}
