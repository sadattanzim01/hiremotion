"use client";

import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { contactFields } from "@/config/profile-sections";
import { ApiError } from "@/lib/api/errors";
import { updateProfile } from "@/lib/profile/api";
import {
  toBody,
  toFormValues,
  validate,
  type FormErrors,
} from "@/lib/profile/form";
import { useProfileMutation } from "@/lib/profile/hooks";
import type { Link, Profile, ProfileUpdate } from "@/lib/profile/types";

import { FormField } from "./form-field";
import { cleanLinks, LinksEditor } from "./links-editor";

export function ContactCard({ profile }: { profile: Profile }) {
  const initial = toFormValues(profile, contactFields);
  const [values, setValues] = useState(initial);
  const [links, setLinks] = useState<Link[]>(profile.links ?? []);
  const [errors, setErrors] = useState<FormErrors>({});
  const save = useProfileMutation(profile.id, (body: ProfileUpdate) =>
    updateProfile(profile.id, body),
  );

  const dirty =
    contactFields.some((f) => values[f.name] !== initial[f.name]) ||
    JSON.stringify(links) !== JSON.stringify(profile.links ?? []);

  function reset() {
    setValues(initial);
    setLinks(profile.links ?? []);
    setErrors({});
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validate(values, contactFields);
    const cleaned = cleanLinks(links);
    if (cleaned.some((link) => !link.label || !link.url)) {
      found.links = "Each link needs a label and a URL";
    }
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    const body = { ...toBody(values, contactFields), links: cleaned };
    save.mutate(body as ProfileUpdate, {
      onSuccess: () => toast.success("Profile saved"),
      onError: (error) => {
        if (error instanceof ApiError) setErrors(error.fieldErrors);
      },
    });
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h3>Contact and summary</h3>
        </CardTitle>
        <CardDescription>
          Shown at the top of every resume and cover letter.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          aria-label="Contact and summary"
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={onSubmit}
          noValidate
        >
          {contactFields.map((field) => (
            <FormField
              key={field.name}
              field={field}
              value={values[field.name] ?? ""}
              error={errors[field.name]}
              disabled={save.isPending}
              onChange={(value) =>
                setValues((prev) => ({ ...prev, [field.name]: value }))
              }
            />
          ))}
          <LinksEditor
            value={links}
            onChange={setLinks}
            disabled={save.isPending}
          />
          {errors.links && (
            <p className="text-xs text-destructive sm:col-span-2">
              {errors.links}
            </p>
          )}
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button
              type="button"
              variant="ghost"
              disabled={!dirty || save.isPending}
              onClick={reset}
            >
              Reset
            </Button>
            <Button type="submit" disabled={!dirty || save.isPending}>
              {save.isPending ? "Saving…" : "Save"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
