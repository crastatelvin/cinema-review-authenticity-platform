import { PageHero } from "../../../components/ui";
export const metadata = {
  title: "Privacy Policy — Cineverity",
  description: "How Cineverity handles account data, review data, author identifiers, and retention.",
};

export default function PrivacyPage() {
  return (
    <main className="container cv-main" style={{ maxWidth: 900 }}>
      <PageHero eyebrow="Legal" title="Privacy Policy" lead="How account and review data are handled, retained, and protected. · Last updated: 2026-12-08" />

      <section className="glass" style={{ padding: 26, marginTop: 16, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Account data</h2>
        <p>
          We store your email address and magic-link session records to authenticate you.
          Sessions are HttpOnly cookies with an expiry; we do not store passwords. API keys are
          stored hashed and shown once at creation.
        </p>
      </section>

      <section className="glass" style={{ padding: 26, marginTop: 14, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Review data</h2>
        <ul>
          <li>Only public, logged-out review content or data provided under agreement is collected.</li>
          <li>Reviewer display names are not republished; author identifiers are salted-hash pseudonyms.</li>
          <li>Raw review text is access-limited, encrypted at rest in production, and retained per the published schedule.</li>
          <li>Published reports contain aggregates and short evidence snippets, never raw dumps.</li>
        </ul>
      </section>

      <section className="glass" style={{ padding: 26, marginTop: 14, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>AI features</h2>
        <p>
          The optional AI assistant explains stored analyses through tools. Review text is not sent
          to external LLM providers unless your organisation explicitly opts in (see the data
          residency decision record); the risk score is never computed by a model.
        </p>
      </section>

      <section className="glass" style={{ padding: 26, marginTop: 14, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Your rights</h2>
        <p>
          You may request access, correction, or deletion of your account data, and may opt out of
          product emails. Data residency for the deployment is pinned per deployment (ADR 0001).
          Contact the operator via the address on your account emails.
        </p>
      </section>
    </main>
  );
}
