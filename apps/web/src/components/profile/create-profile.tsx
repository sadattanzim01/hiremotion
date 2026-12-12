"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api/errors";
import { $api } from "@/lib/api/query";
import { createProfile } from "@/lib/profile/api";

export function CreateProfile() {
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();
  const queryClient = useQueryClient();
  const create = useMutation({
    mutationFn: createProfile,
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: $api.queryOptions("get", "/profiles").queryKey,
      }),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Full name is required");
      return;
    }
    setError(undefined);
    create.mutate(
      { full_name: name.trim() },
      {
        onError: (err) => {
          if (err instanceof ApiError) setError(err.fieldErrors.full_name);
        },
      },
    );
  }

  return (
    <Card className="mx-auto w-full max-w-md">
      <CardHeader>
        <CardTitle>
          <h3>Create your profile</h3>
        </CardTitle>
        <CardDescription>
          Enter it once. Resumes, cover letters and interview questions are
          built from it.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form className="flex flex-col gap-3" onSubmit={onSubmit} noValidate>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="new-profile-name">Full name</Label>
            <Input
              id="new-profile-name"
              value={name}
              autoFocus
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? "new-profile-error" : undefined}
              onChange={(event) => setName(event.target.value)}
            />
            {error && (
              <p id="new-profile-error" className="text-xs text-destructive">
                {error}
              </p>
            )}
          </div>
          <Button type="submit" disabled={create.isPending}>
            {create.isPending ? "Creating…" : "Create profile"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
