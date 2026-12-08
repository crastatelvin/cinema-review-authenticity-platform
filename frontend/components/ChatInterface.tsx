"use client";

import { useState } from "react";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Button } from "@astryxdesign/core/Button";
import { PageHero } from "./ui";
import { Reveal } from "../lib/motion";
import { providerHeaders } from "../lib/byok";

// Server-side proxy; see lib/api.ts (P0-08). No keys in the client bundle.
const API_BASE = "/api/backend";

export default function ChatInterface() {
  const [message, setMessage] = useState("");
  const [jobId, setJobId] = useState("");
  const [reply, setReply] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);

  async function send() {
    setReply([]);
    setLoading(true);
    const res = await fetch(`${API_BASE}/api/v1/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...providerHeaders() },
      body: JSON.stringify({ message, run_id: jobId ? Number(jobId) : undefined })
    });
    if (!res.body) {
      setLoading(false);
      return;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value);
      const tokens = chunk
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.replace("data:", "").trim())
        .filter(Boolean);
      if (tokens.length) setReply((prev) => [...prev, ...tokens]);
    }
    setLoading(false);
  }

  return (
    <main className="container cv-main">
      <PageHero
        eyebrow="AI Explanation"
        title="AI Explanation Chat"
        lead="Ask follow-up questions. Add a job id for context-aware explanation of a completed analysis — answers cite stored aggregates, never recompute scores."
      />

      <Reveal>
        <section className="glass gold-ring" style={{ padding: 24 }}>
          <div style={{ display: "grid", gap: 14, marginBottom: 16 }}>
            <TextInput
              label="Job / run id (optional)"
              value={jobId}
              onChange={(value) => setJobId(value)}
              placeholder="Optional job id (e.g. 5)"
              width="100%"
            />
            <TextInput
              label="Your question"
              value={message}
              onChange={(value) => setMessage(value)}
              placeholder="Ask why this movie looks suspicious..."
              width="100%"
              onEnter={() => { if (message.trim() && !loading) void send(); }}
            />
          </div>
          <Button
            label={loading ? "Streaming..." : "Send"}
            variant="primary"
            size="lg"
            onClick={() => void send()}
            isLoading={loading}
            isDisabled={loading || !message.trim()}
          />
        </section>
      </Reveal>

      <Reveal delayClass="reveal-d1">
        <section className="glass" style={{ marginTop: 16, padding: 24, minHeight: 190 }}>
          <div className="eyebrow" style={{ marginBottom: 12 }}>Live Response</div>
          {reply.length ? (
            <p style={{ lineHeight: 1.8, margin: 0, animation: "cv-page-in .5s ease both" }}>{reply.join(" ")}</p>
          ) : loading ? (
            <p className="typing-dots" aria-label="Streaming"><span /><span /><span /></p>
          ) : (
            <p className="muted" style={{ margin: 0 }}>No response yet. Send a message to start streaming output.</p>
          )}
        </section>
      </Reveal>
    </main>
  );
}
