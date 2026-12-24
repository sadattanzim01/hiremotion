import type { Bullet, CustomSection, Item, Profile } from "@/lib/profile/types";

const stamp = {
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

export function makeBullet(id: string, text: string, itemId = "exp-1"): Bullet {
  return {
    ...stamp,
    id,
    text,
    tags: [],
    position: 0,
    experience_id: itemId,
    project_id: null,
    education_id: null,
    volunteering_id: null,
    custom_item_id: null,
  };
}

export function makeExperience(
  id: string,
  title: string,
  bullets: Bullet[] = [],
): Item<"experiences"> {
  return {
    ...stamp,
    id,
    profile_id: "p-1",
    title,
    company: "Acme",
    location: null,
    start_date: "2022-01",
    end_date: null,
    is_current: true,
    position: 0,
    tags: [],
    bullets,
  };
}

export function makeVolunteering(
  id: string,
  role: string,
  bullets: Bullet[] = [],
): Item<"volunteering"> {
  return {
    ...stamp,
    id,
    profile_id: "p-1",
    role,
    organization: "Code Club",
    location: null,
    start_date: "2021",
    end_date: "2022",
    is_current: false,
    position: 0,
    tags: [],
    bullets,
  };
}

export function makeCustomItem(
  id: string,
  title: string,
  bullets: Bullet[] = [],
  sectionId = "cs-1",
): Item<"custom_items"> {
  return {
    ...stamp,
    id,
    section_id: sectionId,
    title,
    subtitle: null,
    location: null,
    url: null,
    start_date: null,
    end_date: null,
    is_current: false,
    position: 0,
    tags: [],
    bullets,
  };
}

export function makeCustomSection(
  id: string,
  title: string,
  items: Item<"custom_items">[] = [],
): CustomSection {
  return { ...stamp, id, profile_id: "p-1", title, position: 0, items };
}

export function makeProfile(overrides: Partial<Profile> = {}): Profile {
  return {
    ...stamp,
    id: "p-1",
    full_name: "Ada Lovelace",
    headline: null,
    email: "ada@example.com",
    phone: null,
    location: null,
    summary: null,
    links: [],
    experiences: [],
    projects: [],
    education: [],
    skills: [],
    certifications: [],
    awards: [],
    volunteering: [],
    custom_sections: [],
    ...overrides,
  };
}
