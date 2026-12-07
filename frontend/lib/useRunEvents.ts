"use client";

import { useEffect, useRef, useState } from "react";
import { parseSseFrames, type RunEventMessage } from "./sse";

/**
 * Live run events via the Next.js proxy (P1-24).
 *
 * EventSource cannot send headers, so this uses fetch + a stream
 * reader (same pattern as the chat UI); the proxy injects the API
 * key server-side. Reconnects with Last-Event-ID so no event is lost
 * across a drop. The backend endpoint is the source of truth
 * (run_events table), so replay after completion also works.
 */
export function useRunEvents(
  runId: string | number | null,
  options?: { onEvent?: (message: RunEventMessage) => void },
) {
  const [events, setEvents] = useState<RunEventMessage[]>([]);
  const [connected, setConnected] = useState(false);
  const lastEventIdRef = useRef<number | null>(null);
  const callbackRef = useRef(options?.onEvent);
  callbackRef.current = options?.onEvent;

  useEffect(() => {
    if (runId === null || runId === "") return;
    let cancelled = false;
    let retryDelay = 500;

    const connect = async () => {
      while (!cancelled) {
        try {
          const headers: Record<string, string> = {};
          if (lastEventIdRef.current !== null) {
            headers["Last-Event-ID"] = String(lastEventIdRef.current);
          }
          const res = await fetch(`/api/backend/api/v1/runs/${runId}/events`, { headers });
          if (!res.ok || !res.body) throw new Error(`SSE connect failed: ${res.status}`);
          setConnected(true);
          retryDelay = 500;
          const reader = res.body.getReader();
          const decoder = new TextDecoder();
          let buffer = "";
          for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const { messages, rest } = parseSseFrames(buffer);
            buffer = rest;
            for (const message of messages) {
              if (message.id !== null) lastEventIdRef.current = message.id;
              setEvents((prev) => [...prev, message]);
              callbackRef.current?.(message);
            }
          }
          setConnected(false);
        } catch {
          setConnected(false);
        }
        if (cancelled) return;
        await new Promise((resolve) => setTimeout(resolve, retryDelay));
        retryDelay = Math.min(retryDelay * 2, 5000);
      }
    };

    connect();
    return () => {
      cancelled = true;
      setConnected(false);
    };
  }, [runId]);

  return { events, connected, lastEventId: lastEventIdRef.current };
}
