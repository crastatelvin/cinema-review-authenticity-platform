import type { NextRequest } from "next/server";

// Server-side proxy to the FastAPI backend (P0-08).
//
// The browser never sees the backend URL or the API key: both are
// read from server-only environment variables here. BACKEND_URL and
// API_KEY must never be prefixed with NEXT_PUBLIC_.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";
const API_KEY = process.env.API_KEY ?? "dev-key";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

async function handle(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const target = `${BACKEND_URL}/${path.join("/")}${req.nextUrl.search}`;

  const headers: Record<string, string> = { "x-api-key": API_KEY };
  const contentType = req.headers.get("content-type");
  if (contentType) headers["content-type"] = contentType;
  // Forward the session cookie so authenticated endpoints work (P3-01).
  const cookie = req.headers.get("cookie");
  if (cookie) headers["cookie"] = cookie;
  const authorization = req.headers.get("authorization");
  if (authorization) headers["authorization"] = authorization;
  // BYOK provider keys (browser-saved, per-request only): forward the
  // allowlisted headers to the backend; they are never stored server-side
  // by this proxy.
  for (const name of [
    "x-cv-provider-tmdb",
    "x-cv-provider-youtube",
    "x-cv-provider-omdb",
    "x-cv-provider-reddit-id",
    "x-cv-provider-reddit-secret",
    "x-cv-provider-openai",
  ]) {
    const value = req.headers.get(name);
    if (value) headers[name] = value;
  }

  const init: RequestInit = { method: req.method, headers, cache: "no-store" };
  if (req.method !== "GET" && req.method !== "HEAD") {
    init.body = await req.text();
  }

  const upstream = await fetch(target, init);
  const responseHeaders = new Headers();
  const upstreamContentType = upstream.headers.get("content-type");
  if (upstreamContentType) responseHeaders.set("content-type", upstreamContentType);
  const retryAfter = upstream.headers.get("retry-after");
  if (retryAfter) responseHeaders.set("retry-after", retryAfter);
  const etag = upstream.headers.get("etag");
  if (etag) responseHeaders.set("etag", etag);
  // Forward Set-Cookie (session login) — multiple values supported.
  const setCookies =
    typeof (upstream.headers as any).getSetCookie === "function"
      ? (upstream.headers as any).getSetCookie()
      : [];
  for (const value of setCookies as string[]) {
    responseHeaders.append("set-cookie", value);
  }

  // Passing the body through streams SSE responses (chat) unchanged.
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
export const DELETE = handle;
