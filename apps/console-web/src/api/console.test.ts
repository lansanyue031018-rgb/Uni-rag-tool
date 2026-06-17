import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchConsoleHealth, fetchModules } from "./console";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Console API", () => {
  it("loads health and modules from the configured base URL", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok", registry: { count: 11 } }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ok: true,
            categories: ["embedding"],
            modules: [],
            count: 0,
            active_modules: {},
          }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);

    await fetchConsoleHealth("http://127.0.0.1:8765");
    await fetchModules("http://127.0.0.1:8765");

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8765/health",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8765/api/modules",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
  });

  it("throws a useful error for an unavailable backend", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("Service unavailable", {
          status: 503,
          statusText: "Service Unavailable",
        }),
      ),
    );

    await expect(fetchConsoleHealth("")).rejects.toThrow(
      "Console API request failed (503)",
    );
  });
});
