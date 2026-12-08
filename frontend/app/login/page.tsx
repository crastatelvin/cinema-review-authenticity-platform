"use client";

import { Suspense, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { requestMagicLink, verifyMagicLink } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

function LoginView() {
  const { t } = useI18n();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [token, setToken] = useState(searchParams.get("token") ?? "");
  const [devToken, setDevToken] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const q = searchParams.get("token");
    if (q) setToken(q);
  }, [searchParams]);

  async function onSend(event: FormEvent) {
    event.preventDefault();
    try {
      setError("");
      const data = await requestMagicLink(email.trim());
      setSent(true);
      if (data.dev_token) {
        setDevToken(data.dev_token);
        setToken(data.dev_token);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    }
  }

  async function onVerify(event: FormEvent) {
    event.preventDefault();
    try {
      setError("");
      await verifyMagicLink(token.trim());
      router.push("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    }
  }

  return (
    <main className="container" style={{ padding: "28px 0 64px", maxWidth: 520 }}>
      <h1>{t("login.title")}</h1>

      <section className="panel" style={{ padding: 18 }}>
        <form onSubmit={onSend} style={{ display: "grid", gap: 10 }}>
          <label htmlFor="email">{t("login.email")}</label>
          <input id="email" className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
          <button className="btn btn-primary" type="submit">{t("login.send")}</button>
        </form>
        {sent ? <p className="muted">{t("login.sent")}</p> : null}
        {devToken ? <p className="muted">{t("login.devhint")}</p> : null}
      </section>

      <section className="panel" style={{ padding: 18, marginTop: 16 }}>
        <form onSubmit={onVerify} style={{ display: "grid", gap: 10 }}>
          <label htmlFor="token">{t("login.token")}</label>
          <input id="token" className="input" required value={token} onChange={(e) => setToken(e.target.value)} />
          <button className="btn btn-primary" type="submit">{t("login.verify")}</button>
        </form>
      </section>

      {error ? <p className="error-text">{error}</p> : null}
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<main className="container" style={{ padding: "28px 0" }}><p className="muted">Loading…</p></main>}>
      <LoginView />
    </Suspense>
  );
}
