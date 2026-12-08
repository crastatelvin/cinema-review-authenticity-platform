export const metadata = {
  title: "Terms of Service — Cineverity",
  description: "Cineverity terms of service: research tool, risk signals not verdicts, acceptable use.",
};

export default function TermsPage() {
  return (
    <main className="container" style={{ padding: "36px 0 64px", maxWidth: 860 }}>
      <h1>Terms of Service</h1>
      <p className="muted">Last updated: 2026-12-08</p>

      <section className="panel" style={{ padding: 18, marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>Service</h2>
        <p>
          Cineverity is a review-authenticity research tool. It collects publicly available or
          licensed review data for film titles, computes explainable risk signals, and presents
          aggregate results with confidence intervals and coverage disclosures.
        </p>
        <p>
          Scores are statistical signals, not findings of fact about any reviewer, studio, or
          platform. Do not present a Cineverity score as proof of manipulation.
        </p>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Acceptable use</h2>
        <ul>
          <li>No attempt to evade rate limits, quotas, or access controls beyond your plan.</li>
          <li>No redistribution of raw review text obtained through Cineverity.</li>
          <li>No use of scores to defame identifiable individuals.</li>
          <li>Automated/API use must respect the scopes and quotas of your API keys.</li>
        </ul>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Data sources</h2>
        <p>
          Sources are enabled only where access is public and permitted or covered by an
          agreement; blocked sources are disclosed as coverage gaps, never bypassed. See the
          methodology page for current coverage and limitations.
        </p>
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 14 }}>
        <h2 style={{ marginTop: 0 }}>Availability</h2>
        <p>
          The service is provided as-is for research use. Planned maintenance and incidents are
          recorded on the status page. We may suspend keys that abuse the service.
        </p>
      </section>
    </main>
  );
}
