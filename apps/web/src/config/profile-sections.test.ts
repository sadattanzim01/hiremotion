// @vitest-environment node
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { bulletApi, itemApi } from "@/lib/profile/api";
import type { ItemKind } from "@/lib/profile/types";

import {
  contactFields,
  customItemSection,
  profileSections,
} from "./profile-sections";

const allSections = [...profileSections, customItemSection];

type Schema = { required?: string[]; properties: Record<string, unknown> };

const schemas = (
  JSON.parse(
    readFileSync(resolve(__dirname, "../../../api/openapi.json"), "utf8"),
  ) as { components: { schemas: Record<string, Schema> } }
).components.schemas;

const createSchema: Record<ItemKind, string> = {
  experiences: "ExperienceCreate",
  projects: "ProjectCreate",
  education: "EducationCreate",
  skills: "SkillCreate",
  certifications: "CertificationCreate",
  awards: "AwardCreate",
  volunteering: "VolunteeringCreate",
  custom_items: "CustomItemCreate",
};

describe("profile section config", () => {
  it("covers every item kind once, each with API calls", () => {
    const kinds = allSections.map((s) => s.kind);
    expect([...kinds].sort()).toEqual(Object.keys(itemApi).sort());
    for (const section of allSections) {
      expect(section.hasBullets).toBe(section.kind in bulletApi);
    }
  });

  it.each(allSections)(
    "$kind marks the API's required fields as required",
    (section) => {
      const schema = schemas[createSchema[section.kind]]!;
      const required = section.fields
        .filter((f) => f.required)
        .map((f) => f.name);
      expect(required.sort()).toEqual([...(schema.required ?? [])].sort());
      for (const field of section.fields) {
        expect(schema.properties).toHaveProperty(field.name);
      }
      expect(section.dated).toBe("is_current" in schema.properties);
    },
  );

  it("contact fields exist on the profile schema", () => {
    const schema = schemas.ProfileCreate!;
    for (const field of contactFields) {
      expect(schema.properties).toHaveProperty(field.name);
    }
    expect(contactFields.filter((f) => f.required).map((f) => f.name)).toEqual(
      schema.required,
    );
  });
});
