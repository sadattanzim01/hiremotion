"use client";

import { PencilIcon } from "lucide-react";
import { useState, type FocusEvent, type KeyboardEvent } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { removeBullet, updateBullet, type BulletApi } from "@/lib/profile/api";
import { useProfileMutation, useReorder, type Lens } from "@/lib/profile/hooks";
import type { Bullet, BulletCreate, BulletUpdate } from "@/lib/profile/types";

import { ConfirmDelete } from "./confirm-delete";
import { DragHandle, SortableList, type HandleProps } from "./sortable-list";
import { TagInput } from "./tag-input";

export function BulletList({
  api,
  lens,
  itemId,
  itemTitle,
  bullets,
  profileId,
  tagSuggestions,
}: {
  api: BulletApi;
  // Where these bullets sit in the cached profile, for optimistic reorder.
  lens: Lens<Bullet>;
  itemId: string;
  itemTitle: string;
  bullets: Bullet[];
  profileId: string;
  tagSuggestions: string[];
}) {
  const [draft, setDraft] = useState("");
  const create = useProfileMutation(profileId, (body: BulletCreate) =>
    api.create(itemId, body),
  );
  const reorder = useReorder(profileId, lens, (ids) =>
    api.reorder(itemId, ids),
  );

  function add() {
    const text = draft.trim();
    if (!text) return;
    create.mutate({ text }, { onSuccess: () => setDraft("") });
  }

  return (
    <div className="mt-3 flex flex-col gap-2 border-t pt-3 pl-8">
      {bullets.length > 0 && (
        <SortableList
          items={bullets}
          onReorder={(next) => reorder.mutate(next)}
          aria-label={`Bullets for ${itemTitle}`}
          className="gap-1"
        >
          {(bullet, handle) => (
            <BulletRow
              bullet={bullet}
              profileId={profileId}
              tagSuggestions={tagSuggestions}
              handle={handle}
            />
          )}
        </SortableList>
      )}
      <Input
        aria-label={`New bullet for ${itemTitle}`}
        placeholder="Add a bullet and press Enter"
        value={draft}
        disabled={create.isPending}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            add();
          }
        }}
      />
    </div>
  );
}

function BulletRow({
  bullet,
  profileId,
  tagSuggestions,
  handle,
}: {
  bullet: Bullet;
  profileId: string;
  tagSuggestions: string[];
  handle: HandleProps;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(bullet.text);
  const [tags, setTags] = useState(bullet.tags ?? []);
  const update = useProfileMutation(profileId, (body: BulletUpdate) =>
    updateBullet(bullet.id, body),
  );
  const remove = useProfileMutation(profileId, () => removeBullet(bullet.id));
  const short =
    bullet.text.length > 40 ? `${bullet.text.slice(0, 40)}…` : bullet.text;

  function start() {
    setText(bullet.text);
    setTags(bullet.tags ?? []);
    setEditing(true);
  }

  function cancel() {
    setEditing(false);
  }

  function save() {
    const trimmed = text.trim();
    const sameTags = JSON.stringify(tags) === JSON.stringify(bullet.tags ?? []);
    if (!trimmed || (trimmed === bullet.text && sameTags)) {
      cancel();
      return;
    }
    update.mutate(
      { text: trimmed, tags },
      { onSuccess: () => setEditing(false) },
    );
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      save();
    } else if (event.key === "Escape") {
      event.preventDefault();
      cancel();
    }
  }

  // Saves when focus leaves the editor, not when it moves to the tags.
  function onBlur(event: FocusEvent<HTMLDivElement>) {
    if (!event.currentTarget.contains(event.relatedTarget)) save();
  }

  return (
    <div className="flex items-start gap-1.5">
      <DragHandle label={`Move bullet: ${short}`} {...handle} />
      {editing ? (
        <div className="flex flex-1 flex-col gap-1.5" onBlur={onBlur}>
          <Textarea
            aria-label="Bullet text"
            autoFocus
            rows={2}
            value={text}
            disabled={update.isPending}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <TagInput
            label="Bullet tags"
            value={tags}
            suggestions={tagSuggestions}
            onChange={setTags}
          />
          <p className="text-xs text-muted-foreground">
            Enter saves, Shift+Enter adds a line, Esc cancels.
          </p>
        </div>
      ) : (
        <div className="min-w-0 flex-1 py-1">
          <p className="whitespace-pre-line">{bullet.text}</p>
          {bullet.tags && bullet.tags.length > 0 && (
            <div className="mt-1 flex flex-wrap gap-1">
              {bullet.tags.map((tag) => (
                <Badge key={tag} variant="outline">
                  {tag}
                </Badge>
              ))}
            </div>
          )}
        </div>
      )}
      {!editing && (
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Edit bullet: ${short}`}
          onClick={start}
        >
          <PencilIcon />
        </Button>
      )}
      <ConfirmDelete
        label={`Delete bullet: ${short}`}
        description="This cannot be undone."
        disabled={remove.isPending}
        onConfirm={() => remove.mutate(undefined)}
      />
    </div>
  );
}
