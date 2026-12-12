import type { components } from "@/lib/api/client";

type Schemas = components["schemas"];

export type Profile = Schemas["ProfileRead"];
export type ProfileCreate = Schemas["ProfileCreate"];
export type ProfileUpdate = Schemas["ProfileUpdate"];
export type Link = Schemas["Link"];
export type Bullet = Schemas["BulletRead"];
export type BulletCreate = Schemas["BulletCreate"];
export type BulletUpdate = Schemas["BulletUpdate"];

export interface ItemTypes {
  experiences: {
    read: Schemas["ExperienceRead"];
    create: Schemas["ExperienceCreate"];
    update: Schemas["ExperienceUpdate"];
  };
  projects: {
    read: Schemas["ProjectRead"];
    create: Schemas["ProjectCreate"];
    update: Schemas["ProjectUpdate"];
  };
  education: {
    read: Schemas["EducationRead"];
    create: Schemas["EducationCreate"];
    update: Schemas["EducationUpdate"];
  };
  skills: {
    read: Schemas["SkillRead"];
    create: Schemas["SkillCreate"];
    update: Schemas["SkillUpdate"];
  };
}

export type ItemKind = keyof ItemTypes;
export type Item<K extends ItemKind = ItemKind> = ItemTypes[K]["read"];

// Item kinds whose items carry bullets.
export type BulletKind = {
  [K in ItemKind]: Item<K> extends { bullets: Bullet[] } ? K : never;
}[ItemKind];
