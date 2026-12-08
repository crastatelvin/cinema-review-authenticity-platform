"use client";

import { useEffect, useState } from "react";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { getReview, listReviews } from "../lib/api";
import { AnimatedBar } from "../lib/motion";

interface ReviewItem {
  review_id: number;
  platform: string;
  language: string;
  rating: number | null;
  risk: number | null;
  band: string | null;
  reasons: Array<{ code: string; label: string; contribution?: number }>;
}

interface ReviewDetail {
  review_id: number;
  text: string;
  rating: number | null;
  risk: number | null;
  band: string | null;
  signals: Array<{ signal: string; value: number; confidence: number }>;
  reasons: Array<{ code: string; label: string; evidence?: unknown }>;
}

const PLATFORMS = ["", "tmdb", "reddit", "youtube", "imdb", "bookmyshow", "generic_web"];

function bandVariant(band: string | null): "error" | "warning" | "success" | "neutral" {
  if (band === "high" || band === "critical") return "error";
  if (band === "elevated" || band === "moderate") return "warning";
  if (band === "low") return "success";
  return "neutral";
}

export default function ReviewExplorer({ runId }: { runId: string | number }) {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [platform, setPlatform] = useState("");
  const [detail, setDetail] = useState<ReviewDetail | null>(null);
  const [loading, setLoading] = useState(false);

  async function load(reset: boolean) {
    setLoading(true);
    try {
      const page = await listReviews(runId, {
        limit: 25,
        cursor: reset ? null : cursor,
        platform: platform || undefined,
      });
      setItems((prev) => (reset ? page.items : [...prev, ...page.items]));
      setCursor(page.next_cursor);
      setHasMore(page.has_more);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, platform]);

  async function openReview(reviewId: number) {
    const data = await getReview(runId, reviewId);
    setDetail(data);
  }

  return (
    <section className="glass" style={{ marginTop: 16, padding: 24 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <h3 style={{ margin: 0 }}>Review explorer</h3>
        <label className="muted" style={{ display: "flex", gap: 8, alignItems: "center" }}>
          Platform{" "}
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            aria-label="Filter by platform"
            className="input"
            style={{ width: "auto", padding: "8px 12px" }}
          >
            {PLATFORMS.map((p) => (
              <option key={p || "all"} value={p}>
                {p || "all"}
              </option>
            ))}
          </select>
        </label>
      </div>

      {loading && items.length === 0 ? (
        <div style={{ display: "grid", gap: 10, marginTop: 16 }}>
          <Skeleton height={52} /><Skeleton height={52} index={1} /><Skeleton height={52} index={2} />
        </div>
      ) : null}
      {items.length === 0 && !loading ? <p className="muted">No reviews match this filter.</p> : null}

      <ul style={{ listStyle: "none", margin: "14px 0 0", padding: 0, display: "grid", gap: 8 }}>
        {items.map((item) => (
          <li key={item.review_id}>
            <button
              className="glass lift"
              style={{ textAlign: "left", width: "100%", padding: "13px 16px", cursor: "pointer", color: "inherit", font: "inherit", display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}
              onClick={() => void openReview(item.review_id)}
            >
              <strong>{item.platform}</strong>
              <span className="muted">{item.language}</span>
              <span>
                risk {item.risk !== null ? Math.round(item.risk) : "—"} ({item.band ?? "unscored"})
              </span>
              <Badge variant={bandVariant(item.band)} label={item.band ?? "unscored"} />
              {item.reasons[0] ? <span className="muted">· {item.reasons[0].label}</span> : ""}
            </button>
          </li>
        ))}
      </ul>

      {hasMore ? (
        <div style={{ marginTop: 14 }}>
          <Button label={loading ? "Loading…" : "Load more"} variant="secondary" onClick={() => void load(false)} isDisabled={loading} />
        </div>
      ) : null}

      {detail ? (
        <div key={detail.review_id} className="glass gold-ring" style={{ marginTop: 18, padding: 20, animation: "cv-page-in .5s cubic-bezier(.22,.9,.32,1) both" }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
            <h4 style={{ margin: 0 }}>Review #{detail.review_id} evidence</h4>
            <Badge variant={bandVariant(detail.band)} label={detail.band ?? "unscored"} />
          </div>
          <p style={{ lineHeight: 1.7, margin: "12px 0" }}>{detail.text}</p>
          <p className="muted" style={{ margin: 0 }}>
            risk {detail.risk !== null ? Math.round(detail.risk) : "—"} · band {detail.band ?? "unscored"}
          </p>
          {detail.risk !== null ? (
            <div style={{ marginTop: 12, maxWidth: 420 }}>
              <AnimatedBar percent={detail.risk} color={detail.risk >= 65 ? "var(--bad)" : "var(--cv-gold)"} />
            </div>
          ) : null}
          <ul style={{ display: "grid", gap: 8, margin: "16px 0 0", padding: 0, listStyle: "none" }}>
            {detail.signals.map((s) => (
              <li key={s.signal} className="muted">
                {s.signal}: {s.value.toFixed(2)} (confidence {s.confidence.toFixed(2)})
                <span style={{ display: "block", marginTop: 4, maxWidth: 360 }}>
                  <AnimatedBar percent={s.value * 100} height={5} />
                </span>
              </li>
            ))}
          </ul>
          {detail.reasons.length > 0 ? (
            <ul style={{ marginTop: 14 }}>
              {detail.reasons.map((r) => (
                <li key={r.code}>{r.label}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
