import { describe, expect, it } from "vitest";

import { hasConsoleConnectionError } from "./console-state";

describe("hasConsoleConnectionError", () => {
  it("treats a refetch failure as offline even when cached data exists", () => {
    expect(
      hasConsoleConnectionError({
        healthError: new TypeError("Failed to fetch"),
        modulesError: null,
        healthFailureCount: 0,
        modulesFailureCount: 0,
      }),
    ).toBe(true);
  });

  it("stays online when both queries have no error", () => {
    expect(
      hasConsoleConnectionError({
        healthError: null,
        modulesError: null,
        healthFailureCount: 0,
        modulesFailureCount: 0,
      }),
    ).toBe(false);
  });

  it("treats a paused retry after a failed request as offline", () => {
    expect(
      hasConsoleConnectionError({
        healthError: null,
        modulesError: null,
        healthFailureCount: 1,
        modulesFailureCount: 0,
      }),
    ).toBe(true);
  });
});
