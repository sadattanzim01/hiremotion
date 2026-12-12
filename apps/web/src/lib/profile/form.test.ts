// @vitest-environment node
import { describe, expect, it } from "vitest";

import { toBody, toFormValues, validate, type FieldConfig } from "./form";

const fields: FieldConfig[] = [
  { name: "title", label: "Title", required: true },
  { name: "location", label: "Location" },
  { name: "start_date", label: "Start", type: "date" },
];

describe("profile form helpers", () => {
  it("reads strings and blanks out nulls", () => {
    expect(toFormValues({ title: "Dev", location: null }, fields)).toEqual({
      title: "Dev",
      location: "",
      start_date: "",
    });
  });

  it("trims values and sends blank optional fields as null", () => {
    expect(
      toBody({ title: " Dev ", location: "  ", start_date: "2024" }, fields),
    ).toEqual({ title: "Dev", location: null, start_date: "2024" });
  });

  it("keeps a blank required field as a string", () => {
    expect(toBody({ title: "" }, fields).title).toBe("");
  });

  it("requires required fields and checks partial dates", () => {
    expect(validate({ title: "", start_date: "2024-13" }, fields)).toEqual({
      title: "Title is required",
      start_date: "Use YYYY or YYYY-MM",
    });
    expect(validate({ title: "Dev", start_date: "2024-06" }, fields)).toEqual(
      {},
    );
    expect(validate({ title: "Dev", start_date: "2024" }, fields)).toEqual({});
  });
});
