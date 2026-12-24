"use client";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { profileSections } from "@/config/profile-sections";
import { useProfile, useProfiles } from "@/lib/profile/hooks";
import { allTags } from "@/lib/profile/tags";

import { ContactCard } from "./contact-card";
import { CreateProfile } from "./create-profile";
import { CustomSections } from "./custom-sections";
import { ItemSection } from "./item-section";

export function ProfileEditor() {
  // Single-user: the first profile is the Master Profile.
  const profiles = useProfiles();

  if (profiles.isPending) return <EditorSkeleton />;
  if (profiles.isError) {
    return <LoadError onRetry={() => void profiles.refetch()} />;
  }
  const first = profiles.data[0];
  if (!first) return <CreateProfile />;
  return <ProfileSections profileId={first.id} />;
}

function ProfileSections({ profileId }: { profileId: string }) {
  const query = useProfile(profileId);

  if (query.isPending) return <EditorSkeleton />;
  if (query.isError) return <LoadError onRetry={() => void query.refetch()} />;
  const profile = query.data;
  const tags = allTags(profile);

  return (
    <div className="flex flex-col gap-6">
      {/* Keyed so the form restarts from saved values after each save. */}
      <ContactCard key={profile.updated_at} profile={profile} />
      {profileSections.map((section) => (
        <ItemSection
          key={section.kind}
          section={section}
          profile={profile}
          tagSuggestions={tags}
        />
      ))}
      <CustomSections profile={profile} tagSuggestions={tags} />
    </div>
  );
}

function EditorSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-busy="true">
      <Skeleton className="h-72 w-full rounded-xl" />
      <Skeleton className="h-40 w-full rounded-xl" />
    </div>
  );
}

function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-3 py-16 text-center"
    >
      <p className="text-muted-foreground">
        Could not load your profile. Is the API running?
      </p>
      <Button variant="outline" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
