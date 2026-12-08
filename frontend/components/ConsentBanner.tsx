"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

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
      style={{
        position: "fixed",
        left: 16,
        right: 16,
        bottom: 16,
        zIndex: 60,
        margin: "0 auto",
        maxWidth: 720,
        padding: 16,
      }}
      className="panel"
    >
      <p style={{ margin: "0 0 10px" }}>
        Cineverity uses only an essential sign-in cookie and local preferences (such as language).
        No advertising or cross-site tracking cookies are set. See the{" "}
        <Link href="/legal/privacy">privacy policy</Link>.
      </p>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <button type="button" className="btn btn-primary" onClick={() => choose("essential")}>
          Accept essential only
        </button>
        <button type="button" className="btn" onClick={() => choose("dismissed")}>
          Dismiss
        </button>
      </div>
    </div>
  );
}
