import { PageHero } from "../../../components/ui";
export const metadata = {
  title: "Data Processing Addendum — Cineverity",
  description: "Cineverity DPA summary: processor role, sub-processors, retention, and breach notification.",
};

export default function DpaPage() {
  return (
    <main className="container cv-main" style={{ maxWidth: 900 }}>
      <PageHero eyebrow="Legal" title="Data Processing Addendum" lead="Processor commitments, residency, and incident notification. · Last updated: 2026-12-08" />

      <section className="glass" style={{ padding: 26, marginTop: 16, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Roles</h2>
        <p>
          For account and organisation data you provide, you are the controller and Cineverity is
          the processor. For publicly collected review data, Cineverity is the controller for its
          research purposes, applying salted pseudonymisation of author identifiers.
        </p>
      </section>

      <section className="glass" style={{ padding: 26, marginTop: 14, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Processing commitments</h2>
        <ul>
          <li>Process personal data only on documented instructions / for the service.</li>
          <li>Deployment region pinned via DATA_RESIDENCY_REGION (ADR 0001); no cross-border LLM calls without opt-in.</li>
          <li>Access limited by role-based membership and scoped API keys; sensitive actions audit-logged.</li>
          <li>Backups encrypted; restores tested (see runbooks).</li>
        </ul>
      </section>

      <section className="glass" style={{ padding: 26, marginTop: 14, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Sub-processors</h2>
        <p>
          Infrastructure hosting, email delivery (SMTP), and — only when configured and opted in —
          AI model providers via the AI gateway. The current sub-processor list for your deployment
          is available from the operator on request.
        </p>
      </section>

      <section className="glass" style={{ padding: 26, marginTop: 14, lineHeight: 1.75 }}>
        <h2 style={{ marginTop: 0 }}>Incident notification</h2>
        <p>
          Confirmed personal-data breaches affecting your organisation will be notified without
          undue delay and within 72 hours of confirmation, with affected data categories and
          containment steps.
        </p>
      </section>
    </main>
  );
}
