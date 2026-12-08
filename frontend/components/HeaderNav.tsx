"use client";

import Link from "next/link";
import { useI18n } from "../lib/i18n";

export default function HeaderNav() {
  const { t, lang, toggle } = useI18n();
  return (
    <nav className="nav-links">
      <Link href="/">{t("nav.home")}</Link>
      <Link href="/app">{t("nav.dashboard")}</Link>
      <Link href="/app/new">{t("nav.new")}</Link>
      <Link href="/app/compare">{t("nav.compare")}</Link>
      <Link href="/methodology">{t("nav.methodology")}</Link>
      <Link href="/benchmark">{t("nav.benchmark")}</Link>
      <Link href="/status">{t("nav.status")}</Link>
      <Link href="/login">{t("nav.signin")}</Link>
      <button type="button" className="btn" onClick={toggle} aria-label="Switch language">
        {lang === "en" ? "हिंदी" : "EN"}
      </button>
      <span className="muted" title="Command palette (Ctrl/Cmd+K)">⌘K</span>
    </nav>
  );
}
