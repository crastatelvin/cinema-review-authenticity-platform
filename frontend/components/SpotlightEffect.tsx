"use client";

import { useEffect } from "react";

/**
 * Delegated pointer tracking: sets --mx/--my (percent) on the hovered
 * .glass surface so the CSS spotlight gradient follows the cursor.
 * No-ops on touch / reduced-motion.
 */
export default function SpotlightEffect() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const onMove = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const target = (e.target as HTMLElement | null)?.closest?.(".glass:not(.aurora)") as HTMLElement | null;
        if (!target) return;
        const rect = target.getBoundingClientRect();
        if (rect.width === 0) return;
        target.style.setProperty("--mx", `${(((e.clientX - rect.left) / rect.width) * 100).toFixed(1)}%`);
        target.style.setProperty("--my", `${(((e.clientY - rect.top) / rect.height) * 100).toFixed(1)}%`);
      });
    };
    document.addEventListener("pointermove", onMove, { passive: true });
    return () => {
      document.removeEventListener("pointermove", onMove);
      cancelAnimationFrame(raf);
    };
  }, []);

  return null;
}
