"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { createAnalysis } from "../lib/api";

const EXAMPLES = ["Jawan", "Animal", "Kalki 2898 AD", "12th Fail"];

export default function HomePage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function startAnalysis(event?: FormEvent) {
    event?.preventDefault();
    if (!query.trim()) {
      setError("Enter a movie name or a review page URL.");
      return;
    }
    try {
      setLoading(true);
      setError("");
      const result = await createAnalysis(query.trim());
      router.push(`/analyze/${result.job_id}`);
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
