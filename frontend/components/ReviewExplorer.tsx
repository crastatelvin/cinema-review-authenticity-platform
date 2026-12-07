"use client";

import { useEffect, useState } from "react";
import { getReview, listReviews } from "../lib/api";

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
    <section className="panel" style={{ marginTop: 14, padding: 18 }}>
      <h4 style={{ marginTop: 0 }}>Review explorer</h4>
      <label className="muted">
        Platform{" "}
        <select value={platform} onChange={(e) => setPlatform(e.target.value)} aria-label="Filter by platform">
          {PLATFORMS.map((p) => (
            <option key={p || "all"} value={p}>
              {p || "all"}
            </option>
          ))}
        </select>
      </label>
      {items.length === 0 && !loading ? <p className="muted">No reviews match this filter.</p> : null}
      <ul style={{ listStyle: "none", margin: "12px 0 0", padding: 0 }}>
        {items.map((item) => (
          <li key={item.review_id} style={{ padding: "8px 0", borderTop: "1px solid rgba(255,255,255,0.08)" }}>
            <button
              className="btn"
              style={{ textAlign: "left", width: "100%" }}
              onClick={() => void openReview(item.review_id)}
            >
              <strong>{item.platform}</strong> · {item.language} · risk{" "}
              {item.risk !== null ? Math.round(item.risk) : "—"} ({item.band ?? "unscored"})
              {item.reasons[0] ? ` · ${item.reasons[0].label}` : ""}
            </button>
          </li>
        ))}
      </ul>
      {hasMore ? (
        <button className="btn" style={{ marginTop: 12 }} onClick={() => void load(false)} disabled={loading}>
          {loading ? "Loading…" : "Load more"}
        </button>
      ) : null}
      {detail ? (
        <div style={{ marginTop: 16 }}>
          <h5>Review #{detail.review_id} evidence</h5>
          <p>{detail.text}</p>
          <p className="muted">
            risk {detail.risk !== null ? Math.round(detail.risk) : "—"} · band {detail.band ?? "unscored"}
          </p>
          <ul>
            {detail.signals.map((s) => (
              <li key={s.signal} className="muted">
                {s.signal}: {s.value.toFixed(2)} (confidence {s.confidence.toFixed(2)})
              </li>
            ))}
          </ul>
          {detail.reasons.length > 0 ? (
            <ul>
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
