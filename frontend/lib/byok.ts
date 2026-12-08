// Browser-only provider keys (BYOK).
//
// Keys are saved ONLY in localStorage on this device — never in the
// Cineverity database. When you run an analysis or test a key, the
// relevant key rides along as a per-request header (x-cv-provider-*)
// through the server proxy; the backend uses it ephemerally (resolve +
// one TTL'd Redis park for async workers) and never persists it.

export interface ByokKeys {
  tmdb?: string;
  youtube?: string;
  omdb?: string;
  reddit_id?: string;
  reddit_secret?: string;
  openai?: string;
}

const LS_KEY = "cineverity-byok-v1";

export const BYOK_FIELDS: Array<{ id: keyof ByokKeys; label: string; hint: string }> = [
  { id: "tmdb", label: "TMDB API Key", hint: "Title/movie resolution + TMDB reviews (themoviedb.org → Settings → API)" },
  { id: "youtube", label: "YouTube Data API Key", hint: "Trailer comments (Google Cloud → YouTube Data API v3)" },
  { id: "omdb", label: "OMDb API Key", hint: "Provider ratings baseline (omdbapi.com)" },
  { id: "reddit_id", label: "Reddit Client ID", hint: "Reddit app credentials (reddit.com/prefs/apps) — needs the secret too" },
  { id: "reddit_secret", label: "Reddit Client Secret", hint: "Reddit app credentials (reddit.com/prefs/apps)" },
  { id: "openai", label: "OpenAI API Key", hint: "AI explanation chat (platform.openai.com/api-keys) — your usage, your bill" },
];

export function loadByok(): ByokKeys {
  try {
    const raw = window.localStorage.getItem(LS_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as ByokKeys;
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

export function saveByok(keys: ByokKeys): ByokKeys {
  const clean: ByokKeys = {};
  for (const [k, v] of Object.entries(keys)) {
    if (typeof v === "string" && v.trim()) clean[k as keyof ByokKeys] = v.trim();
  }
  try {
    window.localStorage.setItem(LS_KEY, JSON.stringify(clean));
  } catch {
    // storage unavailable (private mode): keys live in-memory only for this session via load fallback
  }
  return clean;
}

export function clearByok(): void {
  try {
    window.localStorage.removeItem(LS_KEY);
  } catch {
    // ignore
  }
}

/** Headers forwarded (via the proxy) to the backend for this request only. */
export function providerHeaders(keys: ByokKeys = loadByok()): Record<string, string> {
  const headers: Record<string, string> = {};
  const map: Array<[keyof ByokKeys, string]> = [
    ["tmdb", "x-cv-provider-tmdb"],
    ["youtube", "x-cv-provider-youtube"],
    ["omdb", "x-cv-provider-omdb"],
    ["reddit_id", "x-cv-provider-reddit-id"],
    ["reddit_secret", "x-cv-provider-reddit-secret"],
    ["openai", "x-cv-provider-openai"],
  ];
  for (const [field, header] of map) {
    const value = keys[field];
    if (value) headers[header] = value;
  }
  return headers;
}

export interface ProviderTestResult {
  ok: boolean;
  detail: string;
}

async function timedFetch(url: string, init?: RequestInit): Promise<{ status: number; body: unknown }> {
  const started = performance.now();
  const res = await fetch(url, { ...init, cache: "no-store" });
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  void started;
  return { status: res.status, body };
}

/** Live-test a provider key directly in the browser (your key, your network). */
export async function testProvider(field: keyof ByokKeys, keys: ByokKeys): Promise<ProviderTestResult> {
  try {
    if (field === "tmdb") {
      const key = keys.tmdb;
      if (!key) return { ok: false, detail: "No TMDB key entered." };
      const { status } = await timedFetch(`https://api.themoviedb.org/3/configuration?api_key=${encodeURIComponent(key)}`);
      return status === 200
        ? { ok: true, detail: "TMDB key works (configuration endpoint reachable)." }
        : { ok: false, detail: `TMDB rejected the key (HTTP ${status}).` };
    }
    if (field === "youtube") {
      const key = keys.youtube;
      if (!key) return { ok: false, detail: "No YouTube key entered." };
      const { status } = await timedFetch(`https://www.googleapis.com/youtube/v3/videos?part=snippet&id=dQw4w9WgXcQ&key=${encodeURIComponent(key)}`);
      return status === 200
        ? { ok: true, detail: "YouTube key works (videos endpoint reachable)." }
        : { ok: false, detail: `YouTube rejected the key (HTTP ${status}).` };
    }
    if (field === "omdb") {
      const key = keys.omdb;
      if (!key) return { ok: false, detail: "No OMDb key entered." };
      const { status, body } = await timedFetch(`https://www.omdbapi.com/?apikey=${encodeURIComponent(key)}&t=Jawan`);
      const b = body as { Response?: string; Error?: string } | null;
      return status === 200 && b?.Response === "True"
        ? { ok: true, detail: "OMDb key works (title lookup succeeded)." }
        : { ok: false, detail: `OMDb did not accept the key (${b?.Error ?? `HTTP ${status}`}).` };
    }
    if (field === "reddit_id" || field === "reddit_secret") {
      const id = keys.reddit_id;
      const secret = keys.reddit_secret;
      if (!id || !secret) return { ok: false, detail: "Reddit needs both Client ID and Client Secret." };
      const { status, body } = await timedFetch("https://www.reddit.com/api/v1/access_token", {
        method: "POST",
        headers: {
          Authorization: `Basic ${btoa(`${id}:${secret}`)}`,
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: "grant_type=client_credentials",
      });
      const b = body as { access_token?: string } | null;
      return status === 200 && b?.access_token
        ? { ok: true, detail: "Reddit credentials work (token issued)." }
        : { ok: false, detail: `Reddit rejected the credentials (HTTP ${status}). Browsers may also be blocked by Reddit CORS/UA policy — the backend test is authoritative.` };
    }
    if (field === "openai") {
      const key = keys.openai;
      if (!key) return { ok: false, detail: "No OpenAI key entered." };
      const { status } = await timedFetch("https://api.openai.com/v1/models", {
        headers: { Authorization: `Bearer ${key}` },
      });
      return status === 200
        ? { ok: true, detail: "OpenAI key works (models endpoint reachable)." }
        : { ok: false, detail: `OpenAI rejected the key (HTTP ${status}).` };
    }
    return { ok: false, detail: "Unknown provider." };
  } catch (err) {
    return {
      ok: false,
      detail: `Network/CORS error testing this provider from the browser: ${err instanceof Error ? err.message : "unknown error"}`,
    };
  }
}
