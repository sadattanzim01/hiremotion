"use client";

import { PencilIcon, PlusIcon } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { AnySection } from "@/config/profile-sections";
import { bulletApi, itemApi, type ItemApi } from "@/lib/profile/api";
import {
  bulletsLens,
  itemsLens,
  useProfileMutation,
  useReorder,
  type Lens,
} from "@/lib/profile/hooks";
import type {
  BulletKind,
  Item,
  ItemKind,
  Profile,
  ProfileItemKind,
} from "@/lib/profile/types";

import { BulletList } from "./bullet-list";
import { ConfirmDelete } from "./confirm-delete";
import { ItemForm, type ItemBody } from "./item-form";
import { DragHandle, SortableList } from "./sortable-list";

type Editing = { mode: "add" } | { mode: "edit"; item: Item } | null;

// The record that holds a section's items, and where they sit in the profile.
export interface ItemParent {
  id: string;
  lens: Lens<Item>;
}

export function ItemSection({
  section,
  profile,
  tagSuggestions,
  parent = {
    id: profile.id,
    lens: itemsLens(section.kind as ProfileItemKind),
  },
  title = section.title,
  leading,
  actions,
}: {
  section: AnySection;
  profile: Profile;
  tagSuggestions: string[];
  // Defaults to the profile; custom items belong to their section.
  parent?: ItemParent;
  title?: string;
  // Header extras: a drag handle before the title, buttons before "Add".
  leading?: ReactNode;
  actions?: ReactNode;
}) {
  const [editing, setEditing] = useState<Editing>(null);
  // Bodies come from config-driven forms; the server validates their shape.
  const ops = itemApi[section.kind] as ItemApi<ItemKind>;
  type CreateBody = Parameters<typeof ops.create>[1];
  type UpdateBody = Parameters<typeof ops.update>[1];
  const items = parent.lens.get(profile);

  const create = useProfileMutation(profile.id, (body: ItemBody) =>
    ops.create(parent.id, body as unknown as CreateBody),
  );
  const update = useProfileMutation(
    profile.id,
    ({ id, body }: { id: string; body: ItemBody }) =>
      ops.update(id, body as unknown as UpdateBody),
  );
  const remove = useProfileMutation(profile.id, (id: string) => ops.remove(id));
  const reorder = useReorder(profile.id, parent.lens, (ids) =>
    ops.reorder(parent.id, ids),
  );

  async function save(body: ItemBody) {
    if (editing?.mode === "edit") {
      await update.mutateAsync({ id: editing.item.id, body });
    } else {
      await create.mutateAsync(body);
    }
    setEditing(null);
  }

  const headingId = `section-${parent.id === profile.id ? section.kind : parent.id}`;

  return (
    <Card role="region" aria-labelledby={headingId}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {leading}
          <h3 id={headingId}>{title}</h3>
        </CardTitle>
        {section.description && (
          <CardDescription>{section.description}</CardDescription>
        )}
        <CardAction className="flex items-center gap-1">
          {actions}
          <Button
            variant="outline"
            size="sm"
            onClick={() => setEditing({ mode: "add" })}
          >
            <PlusIcon />
            Add {section.noun}
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-muted-foreground">No {title.toLowerCase()} yet.</p>
        ) : (
          <SortableList
            items={items}
            onReorder={(next) => reorder.mutate(next)}
            aria-labelledby={headingId}
          >
            {(item, handle) => {
              const title = itemHeading(item, section);
              return (
                <div className="rounded-lg border p-3">
                  <div className="flex items-start gap-2">
                    <DragHandle label={`Move ${title}`} {...handle} />
                    <ItemSummary item={item} section={section} title={title} />
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Edit ${title}`}
                      onClick={() => setEditing({ mode: "edit", item })}
                    >
                      <PencilIcon />
                    </Button>
                    <ConfirmDelete
                      label={`Delete ${title}`}
                      description={
                        section.hasBullets
                          ? "This also deletes its bullets."
                          : "This cannot be undone."
                      }
                      disabled={remove.isPending}
                      onConfirm={() => remove.mutate(item.id)}
                    />
                  </div>
                  {section.hasBullets && "bullets" in item && (
                    <BulletList
                      api={bulletApi[section.kind as BulletKind]}
                      lens={bulletsLens(parent.lens, item.id)}
                      itemId={item.id}
                      itemTitle={title}
                      bullets={item.bullets}
                      profileId={profile.id}
                      tagSuggestions={tagSuggestions}
                    />
                  )}
                </div>
              );
            }}
          </SortableList>
        )}
      </CardContent>
      <Dialog
        open={editing !== null}
        onOpenChange={(open) => {
          if (!open) setEditing(null);
        }}
      >
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>
              {editing?.mode === "edit" ? "Edit" : "Add"} {section.noun}
            </DialogTitle>
          </DialogHeader>
          {editing && (
            <ItemForm
              section={section}
              item={editing.mode === "edit" ? editing.item : undefined}
              tagSuggestions={tagSuggestions}
              pending={create.isPending || update.isPending}
              onSubmit={save}
              onCancel={() => setEditing(null)}
            />
          )}
        </DialogContent>
      </Dialog>
    </Card>
  );
}

function pick(item: Item, names: string[]): string[] {
  const record = item as unknown as Record<string, unknown>;
  return names
    .map((name) => record[name])
    .filter((v): v is string => typeof v === "string" && v.length > 0);
}

export function itemHeading(item: Item, section: AnySection): string {
  return pick(item, section.heading).join(" · ") || `Untitled ${section.noun}`;
}

export function dateRange(item: Item): string | null {
  if (!("start_date" in item)) return null;
  const end = item.is_current ? "Present" : item.end_date;
  if (!item.start_date && !end) return null;
  return [item.start_date ?? "?", end ?? "?"].join(" – ");
}

function ItemSummary({
  item,
  section,
  title,
}: {
  item: Item;
  section: AnySection;
  title: string;
}) {
  const detail = pick(item, section.detail).join(" · ");
  const dates = section.dated ? dateRange(item) : null;

  return (
    <div className="min-w-0 flex-1">
      <p className="font-medium">{title}</p>
      {(detail || dates) && (
        <p className="text-muted-foreground">
          {[detail, dates].filter(Boolean).join(" · ")}
        </p>
      )}
      {item.tags && item.tags.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {item.tags.map((tag) => (
            <Badge key={tag} variant="outline">
              {tag}
            </Badge>
          ))}
        </div>
      )}
    </div>
  );
}
