"use client";

import { PencilIcon, PlusIcon } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { customItemSection } from "@/config/profile-sections";
import { ApiError } from "@/lib/api/errors";
import { customSectionApi } from "@/lib/profile/api";
import { validate, type FieldConfig } from "@/lib/profile/form";
import {
  customSectionsLens,
  sectionItemsLens,
  useProfileMutation,
  useReorder,
} from "@/lib/profile/hooks";
import type { CustomSection, Profile } from "@/lib/profile/types";

import { ConfirmDelete } from "./confirm-delete";
import { FormField } from "./form-field";
import { ItemSection } from "./item-section";
import { DragHandle, SortableList } from "./sortable-list";

type Editing =
  { mode: "add" } | { mode: "rename"; section: CustomSection } | null;

const titleField: FieldConfig<"title"> = {
  name: "title",
  label: "Title",
  required: true,
  placeholder: "Publications",
};

const headingId = "custom-sections-heading";

export function CustomSections({
  profile,
  tagSuggestions,
}: {
  profile: Profile;
  tagSuggestions: string[];
}) {
  const [editing, setEditing] = useState<Editing>(null);
  const create = useProfileMutation(profile.id, (title: string) =>
    customSectionApi.create(profile.id, { title }),
  );
  const rename = useProfileMutation(
    profile.id,
    ({ id, title }: { id: string; title: string }) =>
      customSectionApi.update(id, { title }),
  );
  const remove = useProfileMutation(profile.id, (id: string) =>
    customSectionApi.remove(id),
  );
  const reorder = useReorder(profile.id, customSectionsLens, (ids) =>
    customSectionApi.reorder(profile.id, ids),
  );
  const sections = profile.custom_sections;

  async function save(title: string) {
    if (editing?.mode === "rename") {
      await rename.mutateAsync({ id: editing.section.id, title });
    } else {
      await create.mutateAsync(title);
    }
    setEditing(null);
  }

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 id={headingId} className="font-medium">
            Custom sections
          </h2>
          <p className="text-muted-foreground">
            Publications, languages, talks or anything else.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => setEditing({ mode: "add" })}
        >
          <PlusIcon />
          Add section
        </Button>
      </div>
      {sections.length > 0 && (
        <SortableList
          items={sections}
          onReorder={(next) => reorder.mutate(next)}
          aria-labelledby={headingId}
          className="gap-6"
        >
          {(section, handle) => (
            <ItemSection
              section={customItemSection}
              profile={profile}
              tagSuggestions={tagSuggestions}
              parent={{ id: section.id, lens: sectionItemsLens(section.id) }}
              title={section.title}
              leading={
                <DragHandle
                  label={`Move section ${section.title}`}
                  {...handle}
                />
              }
              actions={
                <>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Rename section ${section.title}`}
                    onClick={() => setEditing({ mode: "rename", section })}
                  >
                    <PencilIcon />
                  </Button>
                  <ConfirmDelete
                    label={`Delete section ${section.title}`}
                    description="This also deletes its items and their bullets."
                    disabled={remove.isPending}
                    onConfirm={() => remove.mutate(section.id)}
                  />
                </>
              }
            />
          )}
        </SortableList>
      )}
      <Dialog
        open={editing !== null}
        onOpenChange={(open) => {
          if (!open) setEditing(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>
              {editing?.mode === "rename" ? "Rename section" : "Add section"}
            </DialogTitle>
          </DialogHeader>
          {editing && (
            <SectionTitleForm
              label={
                editing.mode === "rename" ? "Rename section" : "Add section"
              }
              initial={editing.mode === "rename" ? editing.section.title : ""}
              pending={create.isPending || rename.isPending}
              onSubmit={save}
              onCancel={() => setEditing(null)}
            />
          )}
        </DialogContent>
      </Dialog>
    </section>
  );
}

function SectionTitleForm({
  label,
  initial,
  pending,
  onSubmit,
  onCancel,
}: {
  label: string;
  initial: string;
  pending: boolean;
  // Rejects with ApiError on a failed save.
  onSubmit: (title: string) => Promise<unknown>;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(initial);
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validate({ title }, [titleField]).title;
    setError(found);
    if (found) return;
    try {
      await onSubmit(title.trim());
    } catch (caught) {
      if (caught instanceof ApiError) setError(caught.fieldErrors.title);
    }
  }

  return (
    <form
      aria-label={label}
      className="flex flex-col gap-4"
      onSubmit={submit}
      noValidate
    >
      <FormField
        field={titleField}
        value={title}
        error={error}
        disabled={pending}
        onChange={setTitle}
      />
      <div className="flex justify-end gap-2">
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
