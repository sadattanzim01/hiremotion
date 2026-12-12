// Turns API objects into string form values and back, driven by field config.

export type FieldType = "text" | "textarea" | "email" | "tel" | "url" | "date";

export interface FieldConfig<Name extends string = string> {
  name: Name;
  label: string;
  type?: FieldType;
  required?: boolean;
  placeholder?: string;
  // Spans the full form width.
  wide?: boolean;
}

export type FormValues = Record<string, string>;
export type FormErrors = Record<string, string>;

// Matches the API's PartialDate: "2024" or "2024-06".
const PARTIAL_DATE = /^\d{4}(-(0[1-9]|1[0-2]))?$/;

export function toFormValues(
  source: object | undefined,
  fields: readonly FieldConfig[],
): FormValues {
  const record = (source ?? {}) as Record<string, unknown>;
  return Object.fromEntries(
    fields.map((field) => {
      const value = record[field.name];
      return [field.name, typeof value === "string" ? value : ""];
    }),
  );
}

// Blank optional fields become null, so PATCH clears them.
export function toBody(
  values: FormValues,
  fields: readonly FieldConfig[],
): Record<string, string | null> {
  return Object.fromEntries(
    fields.map((field) => {
      const value = (values[field.name] ?? "").trim();
      return [field.name, value || field.required ? value : null];
    }),
  );
}

export function validate(
  values: FormValues,
  fields: readonly FieldConfig[],
): FormErrors {
  const errors: FormErrors = {};
  for (const field of fields) {
    const value = (values[field.name] ?? "").trim();
    if (field.required && !value) {
      errors[field.name] = `${field.label} is required`;
    } else if (field.type === "date" && value && !PARTIAL_DATE.test(value)) {
      errors[field.name] = "Use YYYY or YYYY-MM";
    }
  }
  return errors;
}
