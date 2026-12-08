"use client";

import { useState, type FormEvent } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { createRun, resolveTitle, type TitleCandidate } from "../lib/api";
import CandidatePicker from "../components/CandidatePicker";
import { SectionHeading, ErrorBanner } from "../components/ui";
import { useI18n } from "../lib/i18n";
import { Reveal, CountUp } from "../lib/motion";

const EXAMPLES = ["Jawan", "Animal", "Kalki 2898 AD", "12th Fail"];

const SIGNALS: Array<[string, string]> = [
  ["S1", "Deceptive probability"],
  ["S2", "Duplication"],
  ["S3", "Template reuse"],
  ["S4", "Temporal bursts"],
  ["S5", "Rating–text mismatch"],
  ["S6", "Rating distribution"],
  ["S7", "Author concentration"],
  ["S8", "Cross-platform divergence"],
  ["S9", "Language-mix anomaly"],
  ["S10", "Verified-ratio anomaly"],
  ["S11", "Brigade targeting"],
  ["S12", "Coordination graph"],
];

function GoldTitle({ text }: { text: string }) {
  const words = text.split(" ");
  const last = words.pop() ?? "";
  return (
    <>
      {words.join(" ")}{" "}
      <span className="gold-text shimmer-text">{last}</span>
    </>
  );
}

export default function HomePage() {
  const { t } = useI18n();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [candidates, setCandidates] = useState<TitleCandidate[] | null>(null);

  async function launchRun(selectedTmdbId?: number | null) {
    const created = await createRun(query.trim(), selectedTmdbId ?? null);
    router.push(`/analyze/${created.run_id}`);
  }

  async function startAnalysis(event?: FormEvent) {
    event?.preventDefault();
    if (!query.trim()) {
      setError("Enter a movie name or a review page URL.");
      return;
    }
    try {
      setLoading(true);
      setError("");
      setCandidates(null);
      const resolution = await resolveTitle(query.trim());
      if (resolution.input_type === "name") {
        const matches = resolution.candidates ?? [];
        if (matches.length === 0) {
          setError(
            resolution.tmdb_available
              ? "Could not resolve that title. Check the spelling or paste a review-page URL."
              : "Title lookup is unavailable (no TMDB key configured on the server).",
          );
          return;
        }
        if (matches.length > 1) {
          setCandidates(matches);
          return;
        }
        await launchRun(matches[0].tmdb_id);
        return;
      }
      await launchRun();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit analysis");
    } finally {
      setLoading(false);
    }
  }

  async function pickCandidate(candidate: TitleCandidate) {
    try {
      setLoading(true);
      setError("");
      if (candidate.wiki_url) {
        // Key-free fallback candidate: launch by article URL so the exact
        // pick is preserved (tmdb_id is null for these).
        const created = await createRun(candidate.wiki_url);
        router.push(`/analyze/${created.run_id}`);
        return;
      }
      await launchRun(candidate.tmdb_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit analysis");
    } finally {
      setLoading(false);
    }
  }

  const stats: Array<[number, string, string]> = [
    [12, "", t("home.stats.signals")],
    [95, "%", t("home.stats.ci")],
    [10, "+", t("home.stats.sources")],
    [2, "", t("home.stats.lang")],
  ];

  const steps = [
    [t("home.step1.t"), t("home.step1.d")],
    [t("home.step2.t"), t("home.step2.d")],
    [t("home.step3.t"), t("home.step3.d")],
    [t("home.step4.t"), t("home.step4.d")],
  ] as const;

  return (
    <main className="container">
      {/* ── Hero ─────────────────────────────────────────────────── */}
      <section style={{ paddingTop: 34 }}>
        <Reveal>
          <div className="aurora glass gold-ring" style={{ padding: "52px 26px 44px", textAlign: "center" }}>
            <div style={{ position: "relative", zIndex: 1, display: "grid", justifyItems: "center", gap: 18 }}>
              <Image
                src="/brand/cineverity-logo.png"
                alt="Cineverity — Review Authenticity"
                width={1100}
                height={609}
                className="hero-logo floaty"
                priority
              />
              <div className="eyebrow">{t("home.eyebrow")}</div>
              <h1 style={{ margin: 0, fontSize: "clamp(32px,5vw,58px)", lineHeight: 1.06, letterSpacing: "-.015em", maxWidth: 860 }}>
                <GoldTitle text={t("home.title")} />
              </h1>
              <p className="muted" style={{ margin: 0, maxWidth: 740, lineHeight: 1.7, fontSize: 16.5 }}>
                {t("home.lead")}
              </p>

              <form
                onSubmit={startAnalysis}
                style={{ display: "flex", gap: 10, width: "min(760px,100%)", alignItems: "flex-end", flexWrap: "wrap" }}
              >
                <div style={{ flex: 1, minWidth: 260, textAlign: "left" }}>
                  <TextInput
                    label="Movie name or review URL"
                    isLabelHidden
                    value={query}
                    onChange={(value) => setQuery(value)}
                    placeholder={t("home.placeholder")}
                    autoComplete="off"
                    size="lg"
                    hasClear
                  />
                </div>
                <Button
                  label={loading ? t("home.starting") : t("home.analyze")}
                  variant="primary"
                  size="lg"
                  type="submit"
                  isLoading={loading}
                  isDisabled={loading}
                />
              </form>

              {candidates ? (
                <div style={{ width: "min(760px, 100%)" }}>
                  <CandidatePicker candidates={candidates} onPick={(c) => void pickCandidate(c)} disabled={loading} />
                </div>
              ) : null}

              <div className="example-row" aria-label="Example searches">
                <span className="muted">{t("home.try")}</span>
                {EXAMPLES.map((example) => (
                  <button key={example} type="button" className="chip" onClick={() => setQuery(example)}>
                    {example}
                  </button>
                ))}
              </div>

              <ErrorBanner message={error} />
            </div>
          </div>
        </Reveal>

        {/* stats strip */}
        <Reveal delayClass="reveal-d1">
          <div
            style={{
              display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(170px,1fr))", gap: 14, marginTop: 18,
            }}
          >
            {stats.map(([value, suffix, label]) => (
              <div key={label} className="glass lift" style={{ padding: "20px 18px", textAlign: "center" }}>
                <div style={{ fontSize: 34, fontWeight: 800 }} className="gold-text">
                  <CountUp value={value} suffix={suffix} />
                </div>
                <div className="muted" style={{ fontSize: 12.5, marginTop: 4, letterSpacing: ".04em" }}>{label}</div>
              </div>
            ))}
          </div>
        </Reveal>
      </section>

      {/* ── Marquee ticker ───────────────────────────────────────── */}
      <Reveal>
        <div className="cv-marquee" style={{ marginTop: 34 }} aria-hidden>
          <div className="cv-marquee-track">
            {[0, 1].map((dup) => (
              <span key={dup} style={{ display: "flex", gap: 34, paddingRight: 34, whiteSpace: "nowrap" }}>
                {["BookMyShow", "IMDb", "TMDB", "Reddit", "YouTube", "Times of India", "Koimoi", "Bollywood Hungama", "Letterboxd", "Rotten Tomatoes", "S1–S12 Signals", "Confidence Intervals"].map((item) => (
                  <span key={item} style={{ display: "inline-flex", gap: 34, alignItems: "center" }}>
                    <span className="muted" style={{ letterSpacing: ".22em", textTransform: "uppercase", fontSize: 12 }}>{item}</span>
                    <span className="gold-text" aria-hidden>◆</span>
                  </span>
                ))}
              </span>
            ))}
          </div>
        </div>
      </Reveal>

      {/* ── How it works ─────────────────────────────────────────── */}
      <section style={{ paddingTop: 74 }}>
        <SectionHeading eyebrow={t("home.how.eyebrow")} title={t("home.how.title")} />
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(230px,1fr))", gap: 16 }}>
          {steps.map(([title, body], i) => (
            <Reveal key={title} delayClass={`reveal-d${(i % 3) + 1}`}>
              <Card elevation="low">
                <div style={{ padding: "6px 2px" }}>
                  <div className="gold-text" style={{ fontSize: 40, fontWeight: 800, lineHeight: 1 }}>
                    {String(i + 1).padStart(2, "0")}
                  </div>
                  <h3 style={{ margin: "12px 0 8px", fontSize: 18 }}>{title}</h3>
                  <p className="muted" style={{ margin: 0, lineHeight: 1.65, fontSize: 14.5 }}>{body}</p>
                </div>
              </Card>
            </Reveal>
          ))}
        </div>
      </section>

      {/* ── Signal taxonomy ──────────────────────────────────────── */}
      <section style={{ paddingTop: 74 }}>
        <SectionHeading eyebrow={t("home.signals.eyebrow")} title={t("home.signals.title")} />
        <Reveal>
          <div className="glass" style={{ padding: "24px 22px", display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center" }}>
            {SIGNALS.map(([code, label]) => (
              <span
                key={code}
                className="chip lift"
                style={{ cursor: "default", display: "inline-flex", gap: 8, alignItems: "baseline" }}
                title={label}
              >
                <strong className="gold-text">{code}</strong>
                <span className="muted">{label}</span>
              </span>
            ))}
          </div>
        </Reveal>
      </section>

      {/* ── Feature cards (legacy copy preserved) ────────────────── */}
      <section style={{ paddingTop: 74 }}>
        <div className="feature-grid" style={{ padding: 0 }}>
          {[
            ["Cross-platform signals", "Duplicate text, template reuse, rating–sentiment mismatch, burst timing, and language-aware adjustments are combined per platform."],
            ["Indian review ecosystems", "BookMyShow, IMDb India, Times of India, Koimoi, Bollywood Hungama, and Reddit communities — including Hinglish and code-mixed text."],
            ["Explainable output", "Every score traces back to the reviews and signals that produced it, with coverage caveats when a source cannot be reached."],
          ].map(([title, body], i) => (
            <Reveal key={title} delayClass={`reveal-d${i + 1}`}>
              <Card elevation="low">
                <div style={{ padding: "6px 2px" }}>
                  <div className="gold-text" style={{ fontSize: 22, marginBottom: 8 }}>◆</div>
                  <h3 style={{ margin: "0 0 8px" }}>{title}</h3>
                  <p className="muted" style={{ margin: 0, lineHeight: 1.65 }}>{body}</p>
                </div>
              </Card>
            </Reveal>
          ))}
        </div>
      </section>

      {/* ── CTA ──────────────────────────────────────────────────── */}
      <section style={{ padding: "10px 0 84px" }}>
        <Reveal>
          <div className="aurora glass gold-ring" style={{ padding: "44px 26px", textAlign: "center" }}>
            <div style={{ position: "relative", zIndex: 1 }}>
              <h2 style={{ margin: "0 0 10px", fontSize: "clamp(24px,3.4vw,36px)" }}>{t("home.cta.title")}</h2>
              <p className="muted" style={{ margin: "0 auto 22px", maxWidth: 560, lineHeight: 1.65 }}>{t("home.cta.lead")}</p>
              <div style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
                <Link href="/app/new">
                  <Button label={t("home.cta.start")} variant="primary" size="lg" />
                </Link>
                <Link href="/methodology">
                  <Button label={t("home.cta.method")} variant="secondary" size="lg" />
                </Link>
              </div>
            </div>
          </div>
        </Reveal>
      </section>
    </main>
  );
}
