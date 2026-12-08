import type { Metadata } from "next";
import type { ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import "./globals.css";
import Providers from "./providers";
import HeaderNav from "../components/HeaderNav";
import CommandPalette from "../components/CommandPalette";
import ConsentBanner from "../components/ConsentBanner";
import ScrollProgress from "../components/ScrollProgress";
import SpotlightEffect from "../components/SpotlightEffect";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: "Cineverity — Review Authenticity Intelligence",
    template: "%s · Cineverity",
  },
  description:
    "Cross-platform review authenticity analysis for film. Risk scoring, coordination detection, and explainable evidence across Indian and global review ecosystems.",
  applicationName: "Cineverity",
  keywords: [
    "review authenticity",
    "fake review detection",
    "film reviews",
    "Bollywood",
    "Indian cinema",
    "review manipulation",
  ],
  openGraph: {
    type: "website",
    siteName: "Cineverity",
    title: "Cineverity — Review Authenticity Intelligence",
    description:
      "Risk scoring and coordination detection for film reviews across Indian and global platforms.",
    url: siteUrl,
  },
  twitter: {
    card: "summary_large_image",
    title: "Cineverity — Review Authenticity Intelligence",
    description:
      "Risk scoring and coordination detection for film reviews across Indian and global platforms.",
  },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <ScrollProgress />
          <SpotlightEffect />
          <header className="nav">
            <div className="container nav-inner">
              <Link href="/" className="brand lift" aria-label="Cineverity home" style={{ transition: "transform .4s" }}>
                <Image
                  src="/brand/cineverity-mark.png"
                  alt=""
                  width={38}
                  height={38}
                  className="brand-mark"
                  priority
                />
                <span className="brand-name">Cineverity</span>
                <span className="brand-sub">Review<br />Authenticity</span>
              </Link>
              <HeaderNav />
            </div>
          </header>
          <CommandPalette />
          <ConsentBanner />
          {children}
          <footer className="site-footer">
            <div className="container footer-inner">
              <Image
                src="/brand/cineverity-logo.png"
                alt="Cineverity — Review Authenticity"
                width={1100}
                height={609}
                className="footer-logo"
              />
              <p className="muted footer-note">
                An explainable risk signal, not a verdict. Every score should be read with its
                coverage and confidence.{" "}
                <a href="/methodology">Methodology</a> · <a href="/benchmark">Benchmark</a> ·{" "}
                <a href="/status">Status</a> · <a href="/legal/terms">Terms</a> ·{" "}
                <a href="/legal/privacy">Privacy</a> · <a href="/legal/dpa">DPA</a>
              </p>
            </div>
            <hr className="hairline" style={{ margin: 0 }} />
            <div className="container" style={{ padding: "14px 0 20px", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
              <span className="muted" style={{ fontSize: 11.5, letterSpacing: ".18em", textTransform: "uppercase" }}>
                Cineverity — Review Authenticity Intelligence
              </span>
              <span className="muted" style={{ fontSize: 11.5 }}>
                Evidence over accusations · Press ⌘K anywhere
              </span>
            </div>
          </footer>
        </Providers>
      </body>
    </html>
  );
}
