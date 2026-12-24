import type { Profile } from "./types";

// Every tag used anywhere in the profile, for suggestions.
export function allTags(profile: Profile): string[] {
  const tags = new Set<string>();
  const add = (list?: string[]) => list?.forEach((tag) => tags.add(tag));
  for (const item of [
    ...profile.experiences,
    ...profile.projects,
    ...profile.education,
    ...profile.skills,
    ...profile.certifications,
    ...profile.awards,
    ...profile.volunteering,
    ...profile.custom_sections.flatMap((section) => section.items),
  ]) {
    add(item.tags);
    if ("bullets" in item) item.bullets.forEach((b) => add(b.tags));
  }
  return [...tags].sort((a, b) => a.localeCompare(b));
}
