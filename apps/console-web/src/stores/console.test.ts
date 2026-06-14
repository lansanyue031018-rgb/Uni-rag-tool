import { setActivePinia, createPinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

import { useConsoleStore } from "./console";

describe("console store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("tracks the selected module category", () => {
    const store = useConsoleStore();

    store.selectCategory("retrieval");

    expect(store.selectedCategory).toBe("retrieval");
  });
});
