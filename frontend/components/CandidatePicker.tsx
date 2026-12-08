"use client";

import type { TitleCandidate } from "../lib/api";
import { useI18n } from "../lib/i18n";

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
    <section className="panel" style={{ padding: 18, marginTop: 16, textAlign: "left" }}>
      <h3 style={{ marginTop: 0 }}>{t("home.pick")}</h3>
      <div style={{ display: "grid", gap: 10 }}>
        {candidates.map((candidate) => (
          <button
            key={candidate.tmdb_id ?? candidate.name}
            type="button"
            className="btn"
            style={{ display: "flex", gap: 12, alignItems: "center", textAlign: "left" }}
            onClick={() => onPick(candidate)}
            disabled={disabled}
          >
            {candidate.poster_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={candidate.poster_url} alt="" width={40} height={60} />
            ) : null}
            <span>
              <strong>{candidate.name}</strong>{" "}
              <span className="muted">
                ({candidate.year ?? "?"}) · {candidate.original_language ?? "?"} · match{" "}
                {Math.round(candidate.confidence * 100)}%
              </span>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
