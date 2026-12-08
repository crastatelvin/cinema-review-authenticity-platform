"use client";

import { Suspense, useEffect, useState, type FormEvent } from "react";
import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { requestMagicLink, verifyMagicLink } from "../../lib/api";
import { useI18n } from "../../lib/i18n";
import { ErrorBanner } from "../../components/ui";
import { Reveal } from "../../lib/motion";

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
    <main className="container cv-main" style={{ maxWidth: 560 }}>
      <Reveal>
        <div className="aurora glass gold-ring" style={{ padding: "40px 30px 34px", textAlign: "center", marginBottom: 20 }}>
          <div style={{ position: "relative", zIndex: 1, display: "grid", justifyItems: "center", gap: 14 }}>
            <Image src="/brand/cineverity-mark.png" alt="" width={64} height={64} className="brand-mark floaty" priority />
            <div className="eyebrow">{t("login.title")}</div>
            <h1 style={{ margin: 0, fontSize: "clamp(26px,4vw,38px)" }}>
              <span className="gold-text">{t("login.title")}</span> to Cineverity
            </h1>
            <p className="muted" style={{ margin: 0, maxWidth: 420, lineHeight: 1.65 }}>
              Passwordless magic-link sign-in. Your runs, keys, and reports live behind your session.
            </p>
          </div>
        </div>
      </Reveal>

      <Reveal delayClass="reveal-d1">
        <Card elevation="low">
          <form onSubmit={onSend} style={{ display: "grid", gap: 16 }}>
            <TextInput
              label={t("login.email")}
              type="email"
              value={email}
              onChange={(value) => setEmail(value)}
              autoComplete="email"
              width="100%"
              size="lg"
            />
            <Button label={t("login.send")} variant="primary" size="lg" type="submit" />
          </form>
          {sent ? (
            <p style={{ margin: "14px 0 0", color: "var(--good)" }}>{t("login.sent")}</p>
          ) : null}
          {devToken ? <p className="muted" style={{ margin: "10px 0 0", fontSize: 13.5 }}>{t("login.devhint")}</p> : null}
        </Card>
      </Reveal>

      <Reveal delayClass="reveal-d2">
        <div style={{ marginTop: 16 }}>
          <Card elevation="low">
            <form onSubmit={onVerify} style={{ display: "grid", gap: 16 }}>
              <TextInput
                label={t("login.token")}
                value={token}
                onChange={(value) => setToken(value)}
                width="100%"
                size="lg"
              />
              <Button label={t("login.verify")} variant="primary" size="lg" type="submit" />
            </form>
          </Card>
        </div>
      </Reveal>

      <ErrorBanner message={error} />
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<main className="container cv-main"><p className="muted">Loading…</p></main>}>
      <LoginView />
    </Suspense>
  );
}
