"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Card } from "@astryxdesign/core/Card";
import { createApiKey, getMe, listApiKeys, listOrgs, revokeApiKey } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";
import { ErrorBanner, PageHero, LoadingRows } from "../../../components/ui";
import { Reveal } from "../../../lib/motion";

export default function SettingsPage() {
  const { t } = useI18n();
  const [me, setMe] = useState<{ email?: string } | null | undefined>(undefined);
  const [orgs, setOrgs] = useState<Array<{ org_id?: number; id?: number; name: string; role?: string; slug?: string }>>([]);
  const [keys, setKeys] = useState<Array<{ id: number; name: string; key_prefix?: string; revoked: boolean; scopes?: string[] }>>([]);
  const [keyName, setKeyName] = useState("");
  const [newKey, setNewKey] = useState("");
  const [error, setError] = useState("");

  async function refresh() {
    try {
      const meData = await getMe();
      setMe(meData);
      if (!meData) return;
      const [orgData, keyData] = await Promise.all([listOrgs().catch(() => ({ orgs: [] })), listApiKeys().catch(() => ({ keys: [] }))]);
      setOrgs(orgData.orgs ?? []);
      setKeys(keyData.keys ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    }
  }

  useEffect(() => {
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    if (!keyName.trim()) return;
    try {
      setError("");
      const created = await createApiKey(keyName.trim(), ["runs:read", "runs:create"], 1000);
      setNewKey(created.key ?? "");
      setKeyName("");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    }
  }

  async function onRevoke(id: number) {
    try {
      await revokeApiKey(id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    }
  }

  return (
    <main className="container cv-main" style={{ maxWidth: 880 }}>
      <PageHero eyebrow={t("settings.title")} title={t("settings.title")} lead={me?.email ?? undefined} />

      {me === undefined ? <LoadingRows count={2} /> : null}

      {me === null ? (
        <div className="glass gold-ring" style={{ padding: 30, textAlign: "center" }}>
          <p style={{ marginTop: 0 }}>{t("settings.signinfirst")}</p>
          <Link href="/login">
            <Button label={t("nav.signin")} variant="primary" size="lg" />
          </Link>
        </div>
      ) : null}

      {me ? (
        <>
          <Reveal>
            <Card elevation="low">
              <h2 style={{ marginTop: 0 }}>{t("settings.orgs")}</h2>
              {orgs.length === 0 ? <p className="muted">—</p> : (
                <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 10 }}>
                  {orgs.map((org, i) => (
                    <li key={(org.org_id ?? org.id ?? i) as number} className="glass lift" style={{ padding: "14px 18px", display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                      <span aria-hidden className="gold-text" style={{ fontWeight: 800 }}>◆</span>
                      <strong>{org.name}</strong>
                      {org.role ? <Badge variant="info" label={org.role} /> : null}
                      {org.slug ? <span className="muted">· {org.slug}</span> : null}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </Reveal>

          <Reveal delayClass="reveal-d1">
            <div style={{ marginTop: 18 }}>
              <Card elevation="low">
                <h2 style={{ marginTop: 0 }}>{t("settings.keys")}</h2>
                <form onSubmit={onCreate} style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}>
                  <div style={{ flex: 1, minWidth: 220 }}>
                    <TextInput
                      label={t("settings.keyname")}
                      value={keyName}
                      onChange={(value) => setKeyName(value)}
                      placeholder={t("settings.keyname")}
                      width="100%"
                    />
                  </div>
                  <Button label={t("settings.create")} variant="primary" size="lg" type="submit" />
                </form>

                {newKey ? (
                  <div className="glass gold-ring" style={{ marginTop: 16, padding: 16, animation: "cv-page-in .5s ease both" }}>
                    <p className="muted" style={{ margin: "0 0 8px" }}>{t("settings.created")}</p>
                    <code style={{ wordBreak: "break-all", color: "var(--cv-gold-2)" }}>{newKey}</code>
                  </div>
                ) : null}

                {keys.length === 0 ? <p className="muted" style={{ marginTop: 14 }}>—</p> : (
                  <ul style={{ margin: "16px 0 0", padding: 0, listStyle: "none", display: "grid", gap: 10 }}>
                    {keys.map((k) => (
                      <li key={k.id} className="glass lift" style={{ padding: "13px 16px", display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                        <strong>{k.name}</strong>
                        <span className="muted" style={{ fontSize: 13 }}>{k.key_prefix ?? ""}</span>
                        {k.revoked ? <Badge variant="error" label="revoked" /> : <Badge variant="success" label="active" />}
                        {!k.revoked ? (
                          <span style={{ marginLeft: "auto" }}>
                            <Button label={t("settings.revoke")} variant="destructive" size="sm" onClick={() => void onRevoke(k.id)} />
                          </span>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          </Reveal>
        </>
      ) : null}

      <ErrorBanner message={error} />
    </main>
  );
}
