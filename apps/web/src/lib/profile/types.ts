import type { components } from "@/lib/api/client";

type Schemas = components["schemas"];

export type Profile = Schemas["ProfileRead"];
export type ProfileCreate = Schemas["ProfileCreate"];
export type ProfileUpdate = Schemas["ProfileUpdate"];
export type Link = Schemas["Link"];
export type Bullet = Schemas["BulletRead"];
export type BulletCreate = Schemas["BulletCreate"];
export type BulletUpdate = Schemas["BulletUpdate"];
export type CustomSection = Schemas["CustomSectionRead"];
export type CustomSectionCreate = Schemas["CustomSectionCreate"];
export type CustomSectionUpdate = Schemas["CustomSectionUpdate"];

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
  certifications: {
    read: Schemas["CertificationRead"];
    create: Schemas["CertificationCreate"];
    update: Schemas["CertificationUpdate"];
  };
  awards: {
    read: Schemas["AwardRead"];
    create: Schemas["AwardCreate"];
    update: Schemas["AwardUpdate"];
  };
  volunteering: {
    read: Schemas["VolunteeringRead"];
    create: Schemas["VolunteeringCreate"];
    update: Schemas["VolunteeringUpdate"];
  };
  custom_items: {
    read: Schemas["CustomItemRead"];
    create: Schemas["CustomItemCreate"];
    update: Schemas["CustomItemUpdate"];
  };
}

export type ItemKind = keyof ItemTypes;
// Item kinds held directly by the profile.
export type ProfileItemKind = Extract<ItemKind, keyof Profile>;
export type Item<K extends ItemKind = ItemKind> = ItemTypes[K]["read"];

// Item kinds whose items carry bullets.
export type BulletKind = {
  [K in ItemKind]: Item<K> extends { bullets: Bullet[] } ? K : never;
}[ItemKind];
