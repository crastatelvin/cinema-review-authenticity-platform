import { beforeEach, describe, expect, it } from "vitest";

import { BYOK_FIELDS, clearByok, loadByok, providerHeaders, saveByok } from "../lib/byok";

describe("BYOK browser-only key store", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("saves and loads keys from localStorage only", () => {
    saveByok({ tmdb: " tmdb-key ", youtube: "yt-key", openai: "" });
    expect(loadByok()).toEqual({ tmdb: "tmdb-key", youtube: "yt-key" });
    expect(window.localStorage.getItem("cineverity-byok-v1")).toContain("tmdb-key");
  });

  it("clears all keys", () => {
    saveByok({ tmdb: "x" });
    clearByok();
    expect(loadByok()).toEqual({});
    expect(window.localStorage.getItem("cineverity-byok-v1")).toBeNull();
  });

  it("maps stored keys to per-request provider headers", () => {
    const headers = providerHeaders({ tmdb: "t", reddit_id: "rid", reddit_secret: "rsec" });
    expect(headers).toEqual({
      "x-cv-provider-tmdb": "t",
      "x-cv-provider-reddit-id": "rid",
      "x-cv-provider-reddit-secret": "rsec",
    });
    expect(providerHeaders({})).toEqual({});
  });

  it("exposes labelled fields for every supported provider", () => {
    const ids = BYOK_FIELDS.map((f) => f.id);
    expect(ids).toEqual(expect.arrayContaining(["tmdb", "youtube", "omdb", "reddit_id", "reddit_secret", "openai"]));
  });
});
