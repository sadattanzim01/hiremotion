import type { FieldConfig } from "@/lib/profile/form";
import type { ItemKind, ItemTypes, ProfileUpdate } from "@/lib/profile/types";

type ContactField = Exclude<keyof ProfileUpdate, "links">;

// Contact and summary fields, in display order.
export const contactFields: FieldConfig<ContactField>[] = [
  { name: "full_name", label: "Full name", required: true },
  { name: "headline", label: "Headline", placeholder: "Backend engineer" },
  { name: "email", label: "Email", type: "email" },
  { name: "phone", label: "Phone", type: "tel" },
  { name: "location", label: "Location", placeholder: "City, Country" },
  { name: "summary", label: "Summary", type: "textarea", wide: true },
];

// Form fields of an item kind; tags, position and is_current have their own controls.
export type ItemField<K extends ItemKind> = Exclude<
  keyof ItemTypes[K]["create"],
  "tags" | "position" | "is_current"
> &
  string;

export interface SectionConfig<K extends ItemKind = ItemKind> {
  kind: K;
  title: string;
  description: string;
  // Lower-case name of one item: "Add experience".
  noun: string;
  fields: FieldConfig<ItemField<K>>[];
  // Adds start/end dates handling and the "current" checkbox.
  dated: boolean;
  hasBullets: boolean;
  // Fields joined to form the row's heading and its detail line.
  heading: ItemField<K>[];
  detail: ItemField<K>[];
}

export type AnySection = Omit<
  SectionConfig,
  "fields" | "heading" | "detail"
> & {
  fields: FieldConfig[];
  heading: string[];
  detail: string[];
};

function section<K extends ItemKind>(config: SectionConfig<K>): AnySection {
  return config as AnySection;
}

const dates: FieldConfig<"start_date" | "end_date">[] = [
  { name: "start_date", label: "Start", type: "date" },
  { name: "end_date", label: "End", type: "date" },
];

// The items of every custom section; the user names each section.
export const customItemSection: AnySection = section({
  kind: "custom_items",
  title: "Custom section",
  description: "",
  noun: "item",
  dated: true,
  hasBullets: true,
  heading: ["title"],
  detail: ["subtitle", "location", "url"],
  fields: [
    { name: "title", label: "Title", required: true },
    {
      name: "subtitle",
      label: "Subtitle",
      placeholder: "Publisher, venue or level",
    },
    { name: "location", label: "Location" },
    { name: "url", label: "URL", type: "url" },
    ...dates,
  ],
});

// Profile sections, in display order. Each kind needs matching API routes.
export const profileSections: AnySection[] = [
  section({
    kind: "experiences",
    title: "Experience",
    description: "Jobs, internships and contract work.",
    noun: "experience",
    dated: true,
    hasBullets: true,
    heading: ["title"],
    detail: ["company", "location"],
    fields: [
      { name: "title", label: "Title", required: true },
      { name: "company", label: "Company", required: true },
      { name: "location", label: "Location", wide: true },
      ...dates,
    ],
  }),
  section({
    kind: "projects",
    title: "Projects",
    description: "Side projects, open source and coursework.",
    noun: "project",
    dated: true,
    hasBullets: true,
    heading: ["name"],
    detail: ["role", "url"],
    fields: [
      { name: "name", label: "Name", required: true },
      { name: "role", label: "Role" },
      { name: "url", label: "URL", type: "url", wide: true },
      ...dates,
    ],
  }),
  section({
    kind: "education",
    title: "Education",
    description: "Degrees, diplomas and programs.",
    noun: "education",
    dated: true,
    hasBullets: true,
    heading: ["institution"],
    detail: ["degree", "field_of_study", "grade"],
    fields: [
      { name: "institution", label: "Institution", required: true },
      { name: "degree", label: "Degree" },
      { name: "field_of_study", label: "Field of study" },
      { name: "grade", label: "Grade" },
      { name: "location", label: "Location", wide: true },
      ...dates,
    ],
  }),
  section({
    kind: "volunteering",
    title: "Volunteering",
    description: "Unpaid roles, community work and mentoring.",
    noun: "volunteering role",
    dated: true,
    hasBullets: true,
    heading: ["role"],
    detail: ["organization", "location"],
    fields: [
      { name: "role", label: "Role", required: true },
      { name: "organization", label: "Organization", required: true },
      { name: "location", label: "Location", wide: true },
      ...dates,
    ],
  }),
  section({
    kind: "skills",
    title: "Skills",
    description: "Languages, tools and other skills.",
    noun: "skill",
    dated: false,
    hasBullets: false,
    heading: ["name"],
    detail: ["category"],
    fields: [
      { name: "name", label: "Skill", required: true },
      { name: "category", label: "Category", placeholder: "Languages" },
    ],
  }),
  section({
    kind: "certifications",
    title: "Certifications",
    description: "Certificates and licenses.",
    noun: "certification",
    dated: false,
    hasBullets: false,
    heading: ["name"],
    detail: ["issuer", "issue_date"],
    fields: [
      { name: "name", label: "Name", required: true },
      { name: "issuer", label: "Issuer" },
      { name: "issue_date", label: "Issued", type: "date" },
      { name: "expiry_date", label: "Expires", type: "date" },
      { name: "credential_id", label: "Credential ID" },
      { name: "url", label: "URL", type: "url" },
    ],
  }),
  section({
    kind: "awards",
    title: "Awards",
    description: "Honors, prizes and scholarships.",
    noun: "award",
    dated: false,
    hasBullets: false,
    heading: ["title"],
    detail: ["issuer", "date"],
    fields: [
      { name: "title", label: "Title", required: true },
      { name: "issuer", label: "Issuer" },
      { name: "date", label: "Date", type: "date" },
      {
        name: "description",
        label: "Description",
        type: "textarea",
        wide: true,
      },
    ],
  }),
];
