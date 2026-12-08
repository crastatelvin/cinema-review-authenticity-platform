"use client";

import type { ReactNode } from "react";
import { Banner } from "@astryxdesign/core/Banner";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Reveal } from "../lib/motion";

/** Gold-rule section heading used across pages. */
export function SectionHeading({ eyebrow, title, lead }: { eyebrow?: string; title: ReactNode; lead?: ReactNode }) {
  return (
    <Reveal>
      <div style={{ textAlign: "center", marginBottom: 26 }}>
        {eyebrow ? <div className="eyebrow" style={{ marginBottom: 12 }}>{eyebrow}</div> : null}
        <h2 style={{ margin: "0 0 10px", fontSize: "clamp(24px,3.4vw,36px)", letterSpacing: "-.01em" }}>{title}</h2>
        {lead ? <p className="muted" style={{ margin: "0 auto", maxWidth: 640, lineHeight: 1.65 }}>{lead}</p> : null}
      </div>
    </Reveal>
  );
}

/** Page hero band with aurora glow. */
export function PageHero({ eyebrow, title, lead }: { eyebrow?: string; title: ReactNode; lead?: ReactNode }) {
  return (
    <Reveal>
      <div className="aurora glass gold-ring" style={{ padding: "44px 28px", textAlign: "center", marginBottom: 30 }}>
        <div style={{ position: "relative", zIndex: 1 }}>
          {eyebrow ? <div className="eyebrow" style={{ marginBottom: 14 }}>{eyebrow}</div> : null}
          <h1 style={{ margin: "0 0 12px", fontSize: "clamp(30px,4.6vw,50px)", letterSpacing: "-.01em", lineHeight: 1.08 }}>{title}</h1>
          {lead ? <p className="muted" style={{ margin: "0 auto", maxWidth: 680, lineHeight: 1.65 }}>{lead}</p> : null}
        </div>
      </div>
    </Reveal>
  );
}

/** Error banner (Astryx Banner) used instead of raw red text. */
export function ErrorBanner({ message }: { message: string }) {
  if (!message) return null;
  return (
    <div style={{ marginTop: 16 }}>
      <Banner status="error" title={message} collapsible={false} />
    </div>
  );
}

/** Skeleton loading rows (Astryx Skeleton with shimmer). */
export function LoadingRows({ count = 3 }: { count?: number }) {
  return (
    <div style={{ display: "grid", gap: 12, marginTop: 16 }} aria-label="Loading">
      {Array.from({ length: count }).map((_, i) => (
        <Skeleton key={i} height={64} index={i} radius={3} />
      ))}
    </div>
  );
}

/** Empty state panel. */
export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <div className="glass" style={{ padding: 28, textAlign: "center", marginTop: 18 }}>
      <div className="muted">{children}</div>
    </div>
  );
}
