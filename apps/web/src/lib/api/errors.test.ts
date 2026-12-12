// @vitest-environment node
import { describe, expect, it } from "vitest";

import { ApiError, unwrap } from "./errors";

describe("ApiError", () => {
  it("maps 422 body fields to their first message", () => {
    const error = new ApiError(422, {
      detail: [
        {
          type: "x",
          loc: ["body", "end_date"],
          msg: "a current item has no end date",
        },
        { type: "x", loc: ["body", "end_date"], msg: "second" },
        { type: "x", loc: ["body", "links", 0, "url"], msg: "bad url" },
        { type: "x", loc: ["path", "item_id"], msg: "bad id" },
      ],
    });
    expect(error.isValidation).toBe(true);
    expect(error.fieldErrors).toEqual({
      end_date: "a current item has no end date",
      links: "bad url",
    });
    expect(error.message).toBe("a current item has no end date");
  });

  it("uses a string detail as the message", () => {
    const error = new ApiError(404, { detail: "Experience not found" });
    expect(error.message).toBe("Experience not found");
    expect(error.fieldErrors).toEqual({});
  });
});

describe("unwrap", () => {
  it("returns data on success and throws ApiError otherwise", async () => {
    const ok = {
      data: { id: "1" },
      response: new Response(null, { status: 200 }),
    };
    await expect(unwrap(Promise.resolve(ok))).resolves.toEqual({ id: "1" });

    const failed = {
      error: { detail: "nope" },
      response: new Response(null, { status: 404 }),
    };
    await expect(unwrap(Promise.resolve(failed))).rejects.toMatchObject({
      status: 404,
      message: "nope",
    });
  });
});
