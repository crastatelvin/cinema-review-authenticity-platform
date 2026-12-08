"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "../lib/i18n";

export default function HeaderNav() {
  const { t, lang, toggle } = useI18n();
  const pathname = usePathname();
  const active = (href: string) =>
    href === "/" || href === "/app"
      ? pathname === href
      : pathname === href || pathname?.startsWith(`${href}/`);
  const cls = (href: string) => (active(href) ? "nav-active" : undefined);
  return (
    <nav className="nav-links" aria-label="Primary">
      <Link href="/" className={cls("/")}>{t("nav.home")}</Link>
      <Link href="/app" className={cls("/app")}>{t("nav.dashboard")}</Link>
      <Link href="/app/new" className={cls("/app/new")}>{t("nav.new")}</Link>
      <Link href="/app/compare" className={cls("/app/compare")}>{t("nav.compare")}</Link>
      <Link href="/methodology" className={cls("/methodology")}>{t("nav.methodology")}</Link>
      <Link href="/benchmark" className={cls("/benchmark")}>{t("nav.benchmark")}</Link>
      <Link href="/status" className={cls("/status")}>{t("nav.status")}</Link>
      <Link href="/login" style={{ color: "var(--cv-gold-2)", fontWeight: 700 }}>{t("nav.signin")}</Link>
      <button
        type="button"
        className="btn"
        onClick={toggle}
        aria-label="Switch language"
        style={{ padding: "7px 13px", fontSize: 13, borderRadius: 999 }}
      >
        {lang === "en" ? "हिंदी" : "EN"}
      </button>
      <span className="muted" title="Command palette (Ctrl/Cmd+K)" style={{ fontSize: 12, border: "1px solid var(--cv-line-soft)", borderRadius: 8, padding: "4px 8px" }}>
        ⌘K
      </span>
    </nav>
  );
}
