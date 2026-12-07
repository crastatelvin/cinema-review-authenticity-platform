import { describe, expect, it } from "vitest";
import { parseSseFrames } from "../lib/sse";

describe("parseSseFrames", () => {
  it("parses id/event/data frames", () => {
    const { messages, rest } = parseSseFrames(
      'id: 1\nevent: stage\ndata: {"stage":"fetch","count":3}\n\nid: 2\nevent: run.completed\ndata: {"reviews": 10}\n\n',
    );
    expect(rest).toBe("");
    expect(messages).toHaveLength(2);
    expect(messages[0]).toEqual({ id: 1, event: "stage", data: { stage: "fetch", count: 3 } });
    expect(messages[1].event).toBe("run.completed");
    expect(messages[1].id).toBe(2);
  });

  it("buffers partial frames across chunks", () => {
    const first = parseSseFrames('id: 7\nevent: stage\ndata: {"sta');
    expect(first.messages).toHaveLength(0);
    const second = parseSseFrames(first.rest + 'ge":"score"}\n\n');
    expect(second.messages).toHaveLength(1);
    expect(second.messages[0].id).toBe(7);
    expect(second.messages[0].data).toEqual({ stage: "score" });
  });

  it("keeps non-JSON data as string", () => {
    const { messages } = parseSseFrames("id: 1\nevent: stage\ndata: queued\n\n");
    expect(messages[0].data).toBe("queued");
  });
});
