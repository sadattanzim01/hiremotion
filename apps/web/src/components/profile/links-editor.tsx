"use client";

import { PlusIcon, Trash2Icon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { Link } from "@/lib/profile/types";

export function LinksEditor({
  value,
  onChange,
  disabled,
}: {
  value: Link[];
  onChange: (links: Link[]) => void;
  disabled?: boolean;
}) {
  function update(index: number, patch: Partial<Link>) {
    onChange(
      value.map((link, i) => (i === index ? { ...link, ...patch } : link)),
    );
  }

  return (
    <fieldset className="flex flex-col gap-2 sm:col-span-2">
      <legend className="mb-1.5 text-sm font-medium">Links</legend>
      {value.map((link, index) => (
        <div key={index} className="flex gap-2">
          <Input
            aria-label={`Link ${index + 1} label`}
            placeholder="GitHub"
            value={link.label}
            disabled={disabled}
            className="w-36 shrink-0"
            onChange={(event) => update(index, { label: event.target.value })}
          />
          <Input
            aria-label={`Link ${index + 1} URL`}
            type="url"
            placeholder="https://"
            value={link.url}
            disabled={disabled}
            onChange={(event) => update(index, { url: event.target.value })}
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={`Remove link ${index + 1}`}
            disabled={disabled}
            onClick={() => onChange(value.filter((_, i) => i !== index))}
          >
            <Trash2Icon />
          </Button>
        </div>
      ))}
      <Button
        type="button"
        variant="outline"
        size="sm"
        className="self-start"
        disabled={disabled}
        onClick={() => onChange([...value, { label: "", url: "" }])}
      >
        <PlusIcon />
        Add link
      </Button>
    </fieldset>
  );
}

// Drops rows left completely blank.
export function cleanLinks(links: Link[]): Link[] {
  return links
    .map((link) => ({ label: link.label.trim(), url: link.url.trim() }))
    .filter((link) => link.label || link.url);
}
