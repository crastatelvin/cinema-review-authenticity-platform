"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

/** IntersectionObserver visibility hook (reveal animations). */
export function useInView<T extends HTMLElement = HTMLDivElement>(threshold = 0.15) {
  const ref = useRef<T | null>(null);
  const [inView, setInView] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (typeof IntersectionObserver === "undefined") {
      setInView(true);
      return;
    }
    const obs = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setInView(true);
          obs.disconnect();
        }
      },
      { threshold },
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [threshold]);

  return { ref, inView };
}

/** Fade/slide content in when it enters the viewport. */
export function Reveal({
  children,
  delayClass = "",
  className = "",
  as: Tag = "div",
}: {
  children: ReactNode;
  delayClass?: string;
  className?: string;
  as?: "div" | "section" | "article" | "li";
}) {
  const { ref, inView } = useInView<HTMLDivElement>();
  return (
    <Tag ref={ref as never} className={`reveal ${delayClass} ${inView ? "is-visible" : ""} ${className}`}>
      {children}
    </Tag>
  );
}

/** Animated number that counts up when scrolled into view. */
export function CountUp({
  value,
  decimals = 0,
  suffix = "",
  prefix = "",
  durationMs = 1400,
}: {
  value: number;
  decimals?: number;
  suffix?: string;
  prefix?: string;
  durationMs?: number;
}) {
  const { ref, inView } = useInView<HTMLSpanElement>(0.4);
  const [display, setDisplay] = useState(0);

  useEffect(() => {
    if (!inView) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setDisplay(value);
      return;
    }
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(value * eased);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [inView, value, durationMs]);

  return (
    <span ref={ref} style={{ fontVariantNumeric: "tabular-nums" }}>
      {prefix}
      {display.toFixed(decimals)}
      {suffix}
    </span>
  );
}

/** Animated horizontal bar that fills when in view (risk/coverage bars). */
export function AnimatedBar({ percent, color = "var(--cv-gold)", height = 8 }: { percent: number; color?: string; height?: number }) {
  const { ref, inView } = useInView<HTMLDivElement>(0.3);
  const clamped = Math.max(0, Math.min(100, percent));
  return (
    <div ref={ref} style={{ height, borderRadius: 999, background: "rgba(255,255,255,.08)", overflow: "hidden" }}>
      <div
        className="bar-fill"
        style={{
          height: "100%",
          width: inView ? `${clamped}%` : "0%",
          borderRadius: 999,
          background: `linear-gradient(90deg, ${color}, var(--cv-gold-2))`,
          boxShadow: `0 0 14px ${color}`,
        }}
      />
    </div>
  );
}
