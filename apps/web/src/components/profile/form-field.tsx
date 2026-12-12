"use client";

import { useId } from "react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { FieldConfig } from "@/lib/profile/form";
import { cn } from "@/lib/utils";

const INPUT_TYPES = { email: "email", tel: "tel", url: "url" } as const;

export function FormField({
  field,
  value,
  error,
  disabled,
  onChange,
}: {
  field: FieldConfig;
  value: string;
  error?: string;
  disabled?: boolean;
  onChange: (value: string) => void;
}) {
  const id = useId();
  const errorId = `${id}-error`;
  const common = {
    id,
    name: field.name,
    value,
    disabled,
    required: field.required,
    placeholder:
      field.placeholder ?? (field.type === "date" ? "YYYY-MM" : undefined),
    "aria-invalid": error ? true : undefined,
    "aria-describedby": error ? errorId : undefined,
  };

  return (
    <div className={cn("flex flex-col gap-1.5", field.wide && "sm:col-span-2")}>
      <Label htmlFor={id}>
        {field.label}
        {field.required && <span className="text-destructive">*</span>}
      </Label>
      {field.type === "textarea" ? (
        <Textarea
          {...common}
          rows={4}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <Input
          {...common}
          type={
            field.type && field.type in INPUT_TYPES
              ? INPUT_TYPES[field.type as keyof typeof INPUT_TYPES]
              : "text"
          }
          inputMode={field.type === "date" ? "numeric" : undefined}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      {error && (
        <p id={errorId} className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
