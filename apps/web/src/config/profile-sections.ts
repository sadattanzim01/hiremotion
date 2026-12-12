import type { FieldConfig } from "@/lib/profile/form";
import type { ProfileUpdate } from "@/lib/profile/types";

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
