"use client";

import { Badge } from "@astryxdesign/core/Badge";
import type { TitleCandidate } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { AnimatedBar } from "../lib/motion";

export default function CandidatePicker({
  candidates,
  onPick,
  disabled,
}: {
  candidates: TitleCandidate[];
  onPick: (candidate: TitleCandidate) => void;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  return (
    <section className="glass gold-ring" style={{ padding: 20, marginTop: 18, textAlign: "left" }}>
      <div className="eyebrow" style={{ marginBottom: 8 }}>{t("home.pick")}</div>
      <div style={{ display: "grid", gap: 12 }}>
        {candidates.map((candidate) => (
          <button
            key={candidate.tmdb_id ?? candidate.name}
            type="button"
            className="glass lift"
            style={{
              display: "flex", gap: 16, alignItems: "center", textAlign: "left", width: "100%",
              padding: 14, cursor: disabled ? "not-allowed" : "pointer", color: "inherit", font: "inherit",
            }}
            onClick={() => onPick(candidate)}
            disabled={disabled}
          >
            {candidate.poster_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={candidate.poster_url}
                alt=""
                width={46}
                height={69}
                style={{ borderRadius: 10, border: "1px solid var(--cv-line)", boxShadow: "0 10px 24px rgba(0,0,0,.5)" }}
              />
            ) : (
              <span
                aria-hidden
                style={{
                  width: 46, height: 69, borderRadius: 10, display: "grid", placeItems: "center",
                  border: "1px solid var(--cv-line)", color: "var(--cv-gold)", fontSize: 20, fontWeight: 800,
                  background: "linear-gradient(160deg, rgba(232,182,74,.16), rgba(255,255,255,.03))",
                }}
              >
                {candidate.name.slice(0, 1)}
              </span>
            )}
            <span style={{ flex: 1, minWidth: 0 }}>
              <strong style={{ fontSize: 16 }}>{candidate.name}</strong>{" "}
              <span className="muted">
                ({candidate.year ?? "?"}) · {candidate.original_language ?? "?"}
              </span>
              <span style={{ display: "block", marginTop: 8, maxWidth: 260 }}>
                <AnimatedBar percent={candidate.confidence * 100} height={6} />
              </span>
            </span>
            <Badge variant={candidate.confidence >= 0.8 ? "success" : candidate.confidence >= 0.5 ? "warning" : "neutral"} label={`${Math.round(candidate.confidence * 100)}% match`} />
          </button>
        ))}
      </div>
    </section>
  );
}
