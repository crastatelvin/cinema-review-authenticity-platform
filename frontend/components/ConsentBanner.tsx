"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Button } from "@astryxdesign/core/Button";

const KEY = "cineverity-consent";

export default function ConsentBanner() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    try {
      if (!window.localStorage.getItem(KEY)) setVisible(true);
    } catch {
      setVisible(true);
    }
  }, []);

  function choose(value: string) {
    try {
      window.localStorage.setItem(KEY, value);
    } catch {
      // storage unavailable: dismiss for this session only
    }
    setVisible(false);
  }

  if (!visible) return null;

  return (
    <div
      role="region"
      aria-label="Cookie consent"
      className="glass gold-ring"
      style={{
        position: "fixed",
        left: 16,
        right: 16,
        bottom: 16,
        zIndex: 60,
        margin: "0 auto",
        maxWidth: 720,
        padding: 18,
        animation: "cv-page-in .5s cubic-bezier(.22,.9,.32,1) both",
      }}
    >
      <div className="eyebrow" style={{ marginBottom: 8 }}>Privacy</div>
      <p style={{ margin: "0 0 12px", lineHeight: 1.6 }}>
        Cineverity uses only an essential sign-in cookie and local preferences (such as language).
        No advertising or cross-site tracking cookies are set. See the{" "}
        <Link href="/legal/privacy" style={{ color: "var(--cv-gold-2)" }}>privacy policy</Link>.
      </p>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <Button label="Accept essential only" variant="primary" onClick={() => choose("essential")} />
        <Button label="Dismiss" variant="secondary" onClick={() => choose("dismissed")} />
      </div>
    </div>
  );
}
