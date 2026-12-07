// The browser talks only to the Next.js server-side proxy
// (app/api/backend/[...path]/route.ts), which injects the backend
// URL and API key server-side. No NEXT_PUBLIC_* secrets (P0-08).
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
