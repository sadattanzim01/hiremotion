// @vitest-environment node
import { describe, expect, it } from "vitest";

import { moveById } from "./sortable-list";

const rows = [{ id: "a" }, { id: "b" }, { id: "c" }];

describe("moveById", () => {
  it("moves an item to the position of another", () => {
    expect(moveById(rows, "a", "c").map((r) => r.id)).toEqual(["b", "c", "a"]);
    expect(moveById(rows, "c", "a").map((r) => r.id)).toEqual(["c", "a", "b"]);
  });

  it("returns the same list when nothing moves", () => {
    expect(moveById(rows, "a", "a")).toBe(rows);
    expect(moveById(rows, "a", "zzz")).toBe(rows);
  });
});
