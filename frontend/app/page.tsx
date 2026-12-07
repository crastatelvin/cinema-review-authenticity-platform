"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { createRun, resolveTitle, type TitleCandidate } from "../lib/api";

const EXAMPLES = ["Jawan", "Animal", "Kalki 2898 AD", "12th Fail"];

export default function HomePage() {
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
      // P1-25 flow: resolve first; ambiguous names get a confirm step.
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
      await launchRun(candidate.tmdb_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit analysis");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container">
      <section className="hero">
        <Image
          src="/brand/cineverity-logo.png"
          alt="Cineverity — Review Authenticity"
          width={1100}
          height={609}
          className="hero-logo"
          priority
        />
        <h1>Is this film&apos;s review buzz real?</h1>
        <p className="muted hero-lead">
          Search an Indian or global title, or paste a review page URL. Cineverity collects
          cross-platform reviews, measures coordination and manipulation signals, and returns an
          explainable risk score per platform and per review.
        </p>

        <form className="search-bar" onSubmit={startAnalysis}>
          <label htmlFor="query" className="sr-only">
            Movie name or review URL
          </label>
          <input
            id="query"
            className="input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. Jawan, or https://www.bookmyshow.com/movies/..."
            autoComplete="off"
          />
          <button className="btn btn-primary" type="submit" disabled={loading}>
            {loading ? "Starting…" : "Analyze"}
          </button>
        </form>

        {candidates ? (
          <section className="panel" style={{ padding: 18, marginTop: 16, textAlign: "left" }}>
            <h3 style={{ marginTop: 0 }}>Which film did you mean?</h3>
            <div style={{ display: "grid", gap: 10 }}>
              {candidates.map((candidate) => (
                <button
                  key={candidate.tmdb_id ?? candidate.name}
                  type="button"
                  className="btn"
                  style={{ display: "flex", gap: 12, alignItems: "center", textAlign: "left" }}
                  onClick={() => void pickCandidate(candidate)}
                  disabled={loading}
                >
                  {candidate.poster_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={candidate.poster_url} alt="" width={40} height={60} />
                  ) : null}
                  <span>
                    <strong>{candidate.name}</strong>{" "}
                    <span className="muted">
                      ({candidate.year ?? "?"}) · {candidate.original_language ?? "?"} · match{" "}
                      {Math.round(candidate.confidence * 100)}%
                    </span>
                  </span>
                </button>
              ))}
            </div>
          </section>
        ) : null}

        <div className="example-row" aria-label="Example searches">
          <span className="muted">Try:</span>
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              className="chip"
              onClick={() => setQuery(example)}
            >
              {example}
            </button>
          ))}
        </div>

        {error ? <p className="error-text">{error}</p> : null}
      </section>

      <section className="feature-grid">
        <article className="panel feature-card">
          <h3>Cross-platform signals</h3>
          <p className="muted">
            Duplicate text, template reuse, rating–sentiment mismatch, burst timing, and
            language-aware adjustments are combined per platform.
          </p>
        </article>
        <article className="panel feature-card">
          <h3>Indian review ecosystems</h3>
          <p className="muted">
            BookMyShow, IMDb India, Times of India, Koimoi, Bollywood Hungama, and Reddit
            communities — including Hinglish and code-mixed text.
          </p>
        </article>
        <article className="panel feature-card">
          <h3>Explainable output</h3>
          <p className="muted">
            Every score traces back to the reviews and signals that produced it, with coverage
            caveats when a source cannot be reached.
          </p>
        </article>
      </section>
    </main>
  );
}
