"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import CandidatePicker from "../../../components/CandidatePicker";
import { createRun, planTitle } from "../../../lib/api";
import type { TitleCandidate } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";

type SourcePlan = { key: string; mode: string; enabled: boolean; reason: string };

export default function NewRunPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [candidates, setCandidates] = useState<TitleCandidate[] | null>(null);
  const [plan, setPlan] = useState<{ sources: SourcePlan[]; input_type: string } | null>(null);
  const [selected, setSelected] = useState<TitleCandidate | null>(null);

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
      const planned = await preview(query.trim());
      // If the resolver returned candidates, planTitle already picked the first;
      // surface all candidates via a resolve through plan selection when needed.
      // We re-use the plan response's selected title plus wizard launch path:
      setPlan(planned);
      if (planned.selected) {
        setSelected(planned.selected as TitleCandidate);
      }
      // Launch directly when a single resolution was confident; the home flow
      // remains the candidate-picker entry point for ambiguous names.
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
      await preview(query.trim(), candidate.tmdb_id);
      await launch(candidate.tmdb_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container" style={{ padding: "28px 0 64px", maxWidth: 760 }}>
      <h1>{t("wizard.title")}</h1>
      <p className="muted">{t("wizard.lead")}</p>

      <form className="search-bar" style={{ width: "100%" }} onSubmit={onSubmit}>
        <label htmlFor="wizard-query" className="sr-only">Movie name or review URL</label>
        <input id="wizard-query" className="input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("home.placeholder")} autoComplete="off" />
        <button className="btn" type="button" disabled={loading} onClick={(e) => void onPreviewOnly(e)}>{t("wizard.plan")}</button>
        <button className="btn btn-primary" type="submit" disabled={loading}>{loading ? t("home.starting") : t("wizard.launch")}</button>
      </form>

      {candidates ? <CandidatePicker candidates={candidates} onPick={(c) => void pickCandidate(c)} disabled={loading} /> : null}
      {selected ? <p className="muted">Selected: <strong>{selected.name}</strong> ({selected.year ?? "?"})</p> : null}

      {plan ? (
        <section className="panel" style={{ padding: 18, marginTop: 18 }}>
          <h3 style={{ marginTop: 0 }}>{t("wizard.plan")} · {plan.input_type}</h3>
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {plan.sources.map((s) => (
              <li key={s.key}>
                <strong>{s.key}</strong> — {s.mode} · {s.enabled ? "enabled" : "disabled"} <span className="muted">({s.reason})</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {error ? <p className="error-text">{error}</p> : null}
    </main>
  );
}
