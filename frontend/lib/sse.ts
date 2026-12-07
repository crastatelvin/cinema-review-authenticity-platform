export interface RunEventMessage {
  id: number | null;
  event: string;
  data: unknown;
}

/**
 * Parse complete SSE frames out of a stream buffer.
 * Returns the messages and the unconsumed remainder (a partial frame).
 */
export function parseSseFrames(buffer: string): { messages: RunEventMessage[]; rest: string } {
  const messages: RunEventMessage[] = [];
  let rest = buffer;
  let boundary: number;
  while ((boundary = rest.indexOf("\n\n")) >= 0) {
    const frame = rest.slice(0, boundary);
    rest = rest.slice(boundary + 2);
    let id: number | null = null;
    let event = "message";
    const dataLines: string[] = [];
    for (const line of frame.split("\n")) {
      if (line.startsWith("id:")) {
        const parsed = Number(line.slice(3).trim());
        id = Number.isFinite(parsed) ? parsed : null;
      } else if (line.startsWith("event:")) {
        event = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    let data: unknown = dataLines.join("\n");
    try {
      data = JSON.parse(data as string);
    } catch {
      // keep raw string data
    }
    messages.push({ id, event, data });
  }
  return { messages, rest };
}
