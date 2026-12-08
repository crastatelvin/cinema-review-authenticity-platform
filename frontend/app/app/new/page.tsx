"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Button } from "@astryxdesign/core/Button";
import { Badge } from "@astryxdesign/core/Badge";
import { Card } from "@astryxdesign/core/Card";
import CandidatePicker from "../../../components/CandidatePicker";
import { createRun, planTitle } from "../../../lib/api";
import type { TitleCandidate } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";
import { ErrorBanner, PageHero } from "../../../components/ui";
import { Reveal } from "../../../lib/motion";

type SourcePlan = { key: string; mode: string; enabled: boolean; reason: string };

const STEPS = ["Resolve", "Plan sources", "Launch"];

export default function NewRunPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [candidates, setCandidates] = useState<TitleCandidate[] | null>(null);
  const [plan, setPlan] = useState<{ sources: SourcePlan[]; input_type: string } | null>(null);
  const [selected, setSelected] = useState<TitleCandidate | null>(null);
  const [step, setStep] = useState(0);

  async function preview(input: string, selectedTmdbId?: number | null) {
    const data = await planTitle(input, selectedTmdbId ?? null);
    setPlan(data);
    return data;
  }

  async function launch(tmdbId?: number | null) {
    const created = await createRun(query.trim(), tmdbId ?? null);
    router.push(`/analyze/${created.run_id}`);
  }

  async function onSubmit(event?: FormEvent) {
    event?.preventDefault();
    if (!query.trim()) {
      setError(t("home.placeholder"));
      return;
    }
    try {
      setLoading(true);
      setError("");
      setCandidates(null);
      setPlan(null);
      setSelected(null);
      setStep(1);
      const planned = await preview(query.trim());
      setPlan(planned);
      if (planned.selected) {
        setSelected(planned.selected as TitleCandidate);
      }
      setStep(2);
      await launch(planned.selected?.tmdb_id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  }

  async function onPreviewOnly(event?: FormEvent) {
    event?.preventDefault();
    if (!query.trim()) return;
    try {
      setLoading(true);
      setError("");
      setStep(1);
      await preview(query.trim());
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  }

  async function pickCandidate(candidate: TitleCandidate) {
    try {
      setLoading(true);
      setError("");
      setSelected(candidate);
      if (candidate.wiki_url) {
        const created = await createRun(candidate.wiki_url);
        router.push(`/analyze/${created.run_id}`);
        return;
      }
      await preview(query.trim(), candidate.tmdb_id);
      await launch(candidate.tmdb_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container cv-main" style={{ maxWidth: 860 }}>
      <PageHero eyebrow={t("wizard.title")} title={t("wizard.title")} lead={t("wizard.lead")} />

      {/* stepper */}
      <Reveal>
        <ol style={{ display: "flex", gap: 0, listStyle: "none", padding: 0, margin: "0 0 26px" }} aria-label="Progress">
          {STEPS.map((label, i) => (
            <li key={label} style={{ flex: 1, display: "flex", alignItems: "center", gap: 10 }}>
              <span
                aria-hidden
                style={{
                  width: 34, height: 34, borderRadius: "50%", display: "grid", placeItems: "center", fontWeight: 800, fontSize: 13,
                  border: `1.5px solid ${i <= step ? "var(--cv-gold)" : "rgba(255,255,255,.18)"}`,
                  background: i < step ? "linear-gradient(135deg,var(--cv-gold-2),var(--cv-gold-deep))" : "rgba(255,255,255,.03)",
                  color: i < step ? "#1d1403" : i === step ? "var(--cv-gold-2)" : "#8b93a5",
                  boxShadow: i === step ? "0 0 18px rgba(232,182,74,.35)" : "none",
                  transition: "all .4s",
                }}
              >
                {i < step ? "✓" : i + 1}
              </span>
              <span className="muted" style={{ fontSize: 13, fontWeight: i === step ? 700 : 500, color: i === step ? "#fff" : undefined }}>{label}</span>
              {i < STEPS.length - 1 ? (
                <span aria-hidden style={{ flex: 1, height: 1, margin: "0 10px", background: `linear-gradient(90deg, ${i < step ? "var(--cv-gold)" : "rgba(255,255,255,.14)"}, rgba(255,255,255,.06))` }} />
              ) : null}
            </li>
          ))}
        </ol>
      </Reveal>

      <Reveal>
        <Card elevation="low">
          <form onSubmit={onSubmit} style={{ display: "grid", gap: 16 }}>
            <TextInput
              label="Movie name or review URL"
              isLabelHidden
              value={query}
              onChange={(value) => setQuery(value)}
              placeholder={t("home.placeholder")}
              size="lg"
              width="100%"
              hasClear
            />
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <Button label={t("wizard.plan")} variant="secondary" size="lg" onClick={(e) => void onPreviewOnly(e)} isDisabled={loading} />
              <Button label={loading ? t("home.starting") : t("wizard.launch")} variant="primary" size="lg" type="submit" isLoading={loading} isDisabled={loading} />
            </div>
          </form>
        </Card>
      </Reveal>

      {candidates ? <CandidatePicker candidates={candidates} onPick={(c) => void pickCandidate(c)} disabled={loading} /> : null}
      {selected ? (
        <p className="muted" style={{ marginTop: 14 }}>
          Selected: <strong style={{ color: "#fff" }}>{selected.name}</strong> ({selected.year ?? "?"})
        </p>
      ) : null}

      {plan ? (
        <Reveal>
          <section className="glass gold-ring" style={{ padding: 24, marginTop: 22 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
              <h3 style={{ margin: 0 }}>{t("wizard.plan")}</h3>
              <Badge variant="info" label={plan.input_type} />
            </div>
            <ul style={{ margin: "16px 0 0", padding: 0, listStyle: "none", display: "grid", gap: 8 }}>
              {plan.sources.map((s) => (
                <li key={s.key} className="glass lift" style={{ padding: "12px 16px", display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                  <strong>{s.key}</strong>
                  <span className="muted" style={{ fontSize: 13 }}>{s.mode} · {s.reason}</span>
                  <span style={{ marginLeft: "auto" }}>
                    <Badge variant={s.enabled ? "success" : "neutral"} label={s.enabled ? "enabled" : "disabled"} />
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </Reveal>
      ) : null}

      <ErrorBanner message={error} />
    </main>
  );
}
