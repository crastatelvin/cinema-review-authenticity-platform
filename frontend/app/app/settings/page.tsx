"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { createApiKey, getMe, listApiKeys, listOrgs, revokeApiKey } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";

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
    <main className="container" style={{ padding: "28px 0 64px", maxWidth: 820 }}>
      <h1>{t("settings.title")}</h1>

      {me === undefined ? <p className="muted">{t("common.loading")}</p> : null}
      {me === null ? (
        <section className="panel" style={{ padding: 18 }}>
          <p>{t("settings.signinfirst")}</p>
          <Link className="btn btn-primary" href="/login">{t("nav.signin")}</Link>
        </section>
      ) : null}

      {me ? (
        <>
          <p className="muted">{me.email}</p>

          <section className="panel" style={{ padding: 18, marginTop: 16 }}>
            <h2 style={{ marginTop: 0 }}>{t("settings.orgs")}</h2>
            {orgs.length === 0 ? <p className="muted">—</p> : (
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {orgs.map((org, i) => (
                  <li key={(org.org_id ?? org.id ?? i) as number}>
                    <strong>{org.name}</strong> {org.role ? <span className="muted">({org.role})</span> : null} {org.slug ? <span className="muted">· {org.slug}</span> : null}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="panel" style={{ padding: 18, marginTop: 16 }}>
            <h2 style={{ marginTop: 0 }}>{t("settings.keys")}</h2>
            <form onSubmit={onCreate} className="search-bar" style={{ width: "100%" }}>
              <label htmlFor="key-name" className="sr-only">{t("settings.keyname")}</label>
              <input id="key-name" className="input" value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder={t("settings.keyname")} />
              <button className="btn btn-primary" type="submit">{t("settings.create")}</button>
            </form>

            {newKey ? (
              <div style={{ marginTop: 12 }}>
                <p className="muted">{t("settings.created")}</p>
                <code style={{ wordBreak: "break-all" }}>{newKey}</code>
              </div>
            ) : null}

            {keys.length === 0 ? <p className="muted" style={{ marginTop: 12 }}>—</p> : (
              <ul style={{ margin: "12px 0 0", paddingLeft: 18 }}>
                {keys.map((k) => (
                  <li key={k.id} style={{ marginTop: 6 }}>
                    <strong>{k.name}</strong> <span className="muted">{k.key_prefix ?? ""} {k.revoked ? "(revoked)" : ""}</span>
                    {!k.revoked ? (
                      <button type="button" className="btn" style={{ marginLeft: 8 }} onClick={() => void onRevoke(k.id)}>{t("settings.revoke")}</button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      ) : null}

      {error ? <p className="error-text">{error}</p> : null}
    </main>
  );
}
