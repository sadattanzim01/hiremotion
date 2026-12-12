"use client";

import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import type { AnySection } from "@/config/profile-sections";
import { ApiError } from "@/lib/api/errors";
import {
  toBody,
  toFormValues,
  validate,
  type FormErrors,
} from "@/lib/profile/form";
import type { Item } from "@/lib/profile/types";

import { FormField } from "./form-field";
import { TagInput } from "./tag-input";

export type ItemBody = Record<string, string | string[] | boolean | null>;

export function ItemForm({
  section,
  item,
  tagSuggestions,
  pending,
  onSubmit,
  onCancel,
}: {
  section: AnySection;
  item?: Item;
  tagSuggestions: string[];
  pending: boolean;
  // Rejects with ApiError on a failed save.
  onSubmit: (body: ItemBody) => Promise<unknown>;
  onCancel: () => void;
}) {
  const [values, setValues] = useState(() =>
    toFormValues(item, section.fields),
  );
  const [current, setCurrent] = useState(
    item && "is_current" in item ? Boolean(item.is_current) : false,
  );
  const [tags, setTags] = useState<string[]>(item?.tags ?? []);
  const [errors, setErrors] = useState<FormErrors>({});
  const currentId = useId();
  const tagsId = useId();

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validate(values, section.fields);
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    const body: ItemBody = { ...toBody(values, section.fields), tags };
    if (section.dated) {
      body.is_current = current;
      if (current) body.end_date = null;
    }
    try {
      await onSubmit(body);
    } catch (error) {
      if (error instanceof ApiError) setErrors(error.fieldErrors);
    }
  }

  return (
    <form
      aria-label={`${item ? "Edit" : "Add"} ${section.noun}`}
      className="grid gap-4 sm:grid-cols-2"
      onSubmit={submit}
      noValidate
    >
      {section.fields.map((field) => {
        const endLocked = field.name === "end_date" && current;
        return (
          <FormField
            key={field.name}
            field={field}
            value={endLocked ? "" : (values[field.name] ?? "")}
            error={errors[field.name]}
            disabled={pending || endLocked}
            onChange={(value) =>
              setValues((prev) => ({ ...prev, [field.name]: value }))
            }
          />
        );
      })}
      {section.dated && (
        <div className="flex items-center gap-2 sm:col-span-2">
          <Checkbox
            id={currentId}
            checked={current}
            disabled={pending}
            onCheckedChange={(checked) => setCurrent(checked)}
          />
          <Label htmlFor={currentId}>I am currently here</Label>
        </div>
      )}
      <div className="flex flex-col gap-1.5 sm:col-span-2">
        <Label htmlFor={tagsId}>Tags</Label>
        <TagInput
          id={tagsId}
          value={tags}
          suggestions={tagSuggestions}
          onChange={setTags}
        />
        {errors.tags && (
          <p className="text-xs text-destructive">{errors.tags}</p>
        )}
      </div>
      <div className="flex justify-end gap-2 sm:col-span-2">
        <Button
          type="button"
          variant="ghost"
          disabled={pending}
          onClick={onCancel}
        >
          Cancel
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? "Saving…" : "Save"}
        </Button>
      </div>
    </form>
  );
}
