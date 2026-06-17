import { describe, expect, it } from "vitest";

import { resolveApiBaseUrl } from "./runtime";

describe("resolveApiBaseUrl", () => {
  it("prefers the Electron preload API URL", () => {
    expect(
      resolveApiBaseUrl({
        desktopApiBaseUrl: "http://127.0.0.1:9100/",
        envApiBaseUrl: "http://127.0.0.1:8765/",
      }),
    ).toBe("http://127.0.0.1:9100");
  });

  it("uses a relative API URL when no override is configured", () => {
    expect(resolveApiBaseUrl({})).toBe("");
  });
});
