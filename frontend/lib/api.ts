// The browser talks only to the Next.js server-side proxy
// (app/api/backend/[...path]/route.ts), which injects the backend
// URL and API key server-side. No NEXT_PUBLIC_* secrets (P0-08).
import { providerHeaders } from "./byok";

const API_BASE = "/api/backend";

export async function createAnalysis(query: string) {
  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query })
  });
  if (!res.ok) throw new Error(`Analyze failed: ${res.status}`);
  return res.json();
}

export async function getAnalysis(jobId: string | number) {
  const res = await fetch(`${API_BASE}/api/analyze/${jobId}`, {
    cache: "no-store"
  });
  if (!res.ok) throw new Error(`Fetch analysis failed: ${res.status}`);
  return res.json();
}

// --- v1 API (P1-04/P1-22/P1-25) -------------------------------------------

export interface TitleCandidate {
  tmdb_id: number | null;
  imdb_id: string | null;
  name: string;
  original_name: string | null;
  year: number | null;
  release_date: string | null;
  original_language: string | null;
  poster_url: string | null;
  popularity: number;
  confidence: number;
  wiki_url?: string | null;
}

export interface ResolveResult {
  input_type: string;
  candidates: TitleCandidate[];
  platform: string | null;
  title_hint: string | null;
  tmdb_available: boolean;
}

async function v1Error(res: Response): Promise<Error> {
  let detail = `Request failed: ${res.status}`;
  try {
    const body = await res.json();
    if (body?.detail) detail = body.detail;
  } catch {
    // keep generic detail
  }
  const err = new Error(detail) as Error & { status?: number };
  err.status = res.status;
  return err;
}

export async function resolveTitle(input: string): Promise<ResolveResult> {
  const res = await fetch(`${API_BASE}/api/v1/titles/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...providerHeaders() },
    body: JSON.stringify({ input }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function createRun(query: string, selectedTmdbId?: number | null) {
  const res = await fetch(`${API_BASE}/api/v1/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...providerHeaders() },
    body: JSON.stringify({ query, selected_tmdb_id: selectedTmdbId ?? null }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json() as Promise<{ run_id: number; status: string; estimated_seconds: number }>;
}

/** Returns null when the id is not a v2 run (legacy fallback detection). */
export async function getRun(runId: string | number) {
  const res = await fetch(`${API_BASE}/api/v1/runs/${runId}`, { cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function listReviews(
  runId: string | number,
  opts: { limit?: number; cursor?: string | null; platform?: string; minRisk?: number } = {},
) {
  const params = new URLSearchParams();
  params.set("limit", String(opts.limit ?? 25));
  if (opts.cursor) params.set("cursor", opts.cursor);
  if (opts.platform) params.set("platform", opts.platform);
  if (typeof opts.minRisk === "number") params.set("min_risk", String(opts.minRisk));
  const res = await fetch(`${API_BASE}/api/v1/runs/${runId}/reviews?${params}`, {
    cache: "no-store",
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function getReview(runId: string | number, reviewId: string | number) {
  const res = await fetch(`${API_BASE}/api/v1/runs/${runId}/reviews/${reviewId}`, {
    cache: "no-store",
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function listRuns(limit = 20, offset = 0) {
  const res = await fetch(`${API_BASE}/api/v1/runs?limit=${limit}&offset=${offset}`, { cache: "no-store" });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function compareRuns(runIds: number[]) {
  const res = await fetch(`${API_BASE}/api/v1/comparisons`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ run_ids: runIds }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function planTitle(input: string, selectedTmdbId?: number | null) {
  const res = await fetch(`${API_BASE}/api/v1/titles/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...providerHeaders() },
    body: JSON.stringify({ input, selected_tmdb_id: selectedTmdbId ?? null }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function getMe() {
  const res = await fetch(`${API_BASE}/api/v1/auth/me`, { cache: "no-store" });
  if (res.status === 401) return null;
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function listOrgs() {
  const res = await fetch(`${API_BASE}/api/v1/orgs`, { cache: "no-store" });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function listApiKeys() {
  const res = await fetch(`${API_BASE}/api/v1/api-keys`, { cache: "no-store" });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function createApiKey(name: string, scopes: string[], quotaDaily = 1000) {
  const res = await fetch(`${API_BASE}/api/v1/api-keys`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, scopes, quota_daily: quotaDaily }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function revokeApiKey(keyId: number) {
  const res = await fetch(`${API_BASE}/api/v1/api-keys/${keyId}/revoke`, { method: "POST" });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function requestMagicLink(email: string) {
  const res = await fetch(`${API_BASE}/api/v1/auth/magic-link`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}

export async function verifyMagicLink(token: string) {
  const res = await fetch(`${API_BASE}/api/v1/auth/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!res.ok) throw await v1Error(res);
  return res.json();
}
