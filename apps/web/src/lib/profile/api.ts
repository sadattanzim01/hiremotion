import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";

import type {
  Bullet,
  BulletCreate,
  BulletKind,
  BulletUpdate,
  CustomSectionCreate,
  CustomSectionUpdate,
  ItemKind,
  ItemTypes,
  ProfileCreate,
  ProfileUpdate,
} from "./types";

// parentId is the profile, or for custom items their section.
export interface ItemApi<K extends ItemKind> {
  create(parentId: string, body: ItemTypes[K]["create"]): Promise<unknown>;
  update(id: string, body: ItemTypes[K]["update"]): Promise<unknown>;
  remove(id: string): Promise<unknown>;
  reorder(parentId: string, ids: string[]): Promise<unknown>;
}

// One entry per kind: openapi-fetch needs literal paths to type each call.
export const itemApi: { [K in ItemKind]: ItemApi<K> } = {
  experiences: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/experiences", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/experiences/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/experiences/{item_id}", { params: { path: { item_id } } }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/experiences/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  projects: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/projects", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/projects/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/projects/{item_id}", { params: { path: { item_id } } }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/projects/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  education: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/education", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/education/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/education/{item_id}", { params: { path: { item_id } } }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/education/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  skills: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/skills", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/skills/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/skills/{item_id}", { params: { path: { item_id } } }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/skills/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  certifications: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/certifications", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/certifications/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/certifications/{item_id}", {
          params: { path: { item_id } },
        }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/certifications/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  awards: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/awards", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/awards/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/awards/{item_id}", { params: { path: { item_id } } }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/awards/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  volunteering: {
    create: (profile_id, body) =>
      unwrap(
        api.POST("/profiles/{profile_id}/volunteering", {
          params: { path: { profile_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/volunteering/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/volunteering/{item_id}", {
          params: { path: { item_id } },
        }),
      ),
    reorder: (profile_id, ids) =>
      unwrap(
        api.PUT("/profiles/{profile_id}/volunteering/order", {
          params: { path: { profile_id } },
          body: { ids },
        }),
      ),
  },
  custom_items: {
    create: (section_id, body) =>
      unwrap(
        api.POST("/custom-sections/{section_id}/items", {
          params: { path: { section_id } },
          body,
        }),
      ),
    update: (item_id, body) =>
      unwrap(
        api.PATCH("/custom-items/{item_id}", {
          params: { path: { item_id } },
          body,
        }),
      ),
    remove: (item_id) =>
      unwrap(
        api.DELETE("/custom-items/{item_id}", {
          params: { path: { item_id } },
        }),
      ),
    reorder: (section_id, ids) =>
      unwrap(
        api.PUT("/custom-sections/{section_id}/items/order", {
          params: { path: { section_id } },
          body: { ids },
        }),
      ),
  },
};

export const customSectionApi = {
  create: (profile_id: string, body: CustomSectionCreate) =>
    unwrap(
      api.POST("/profiles/{profile_id}/custom-sections", {
        params: { path: { profile_id } },
        body,
      }),
    ),
  update: (item_id: string, body: CustomSectionUpdate) =>
    unwrap(
      api.PATCH("/custom-sections/{item_id}", {
        params: { path: { item_id } },
        body,
      }),
    ),
  remove: (item_id: string) =>
    unwrap(
      api.DELETE("/custom-sections/{item_id}", {
        params: { path: { item_id } },
      }),
    ),
  reorder: (profile_id: string, ids: string[]) =>
    unwrap(
      api.PUT("/profiles/{profile_id}/custom-sections/order", {
        params: { path: { profile_id } },
        body: { ids },
      }),
    ),
};

export interface BulletApi {
  create(itemId: string, body: BulletCreate): Promise<Bullet>;
  reorder(itemId: string, ids: string[]): Promise<unknown>;
}

export const bulletApi: { [K in BulletKind]: BulletApi } = {
  experiences: {
    create: (item_id, body) =>
      unwrap(
        api.POST("/experiences/{item_id}/bullets", {
          params: { path: { item_id } },
          body,
        }),
      ),
    reorder: (item_id, ids) =>
      unwrap(
        api.PUT("/experiences/{item_id}/bullets/order", {
          params: { path: { item_id } },
          body: { ids },
        }),
      ),
  },
  projects: {
    create: (item_id, body) =>
      unwrap(
        api.POST("/projects/{item_id}/bullets", {
          params: { path: { item_id } },
          body,
        }),
      ),
    reorder: (item_id, ids) =>
      unwrap(
        api.PUT("/projects/{item_id}/bullets/order", {
          params: { path: { item_id } },
          body: { ids },
        }),
      ),
  },
  education: {
    create: (item_id, body) =>
      unwrap(
        api.POST("/education/{item_id}/bullets", {
          params: { path: { item_id } },
          body,
        }),
      ),
    reorder: (item_id, ids) =>
      unwrap(
        api.PUT("/education/{item_id}/bullets/order", {
          params: { path: { item_id } },
          body: { ids },
        }),
      ),
  },
  volunteering: {
    create: (item_id, body) =>
      unwrap(
        api.POST("/volunteering/{item_id}/bullets", {
          params: { path: { item_id } },
          body,
        }),
      ),
    reorder: (item_id, ids) =>
      unwrap(
        api.PUT("/volunteering/{item_id}/bullets/order", {
          params: { path: { item_id } },
          body: { ids },
        }),
      ),
  },
  custom_items: {
    create: (item_id, body) =>
      unwrap(
        api.POST("/custom-items/{item_id}/bullets", {
          params: { path: { item_id } },
          body,
        }),
      ),
    reorder: (item_id, ids) =>
      unwrap(
        api.PUT("/custom-items/{item_id}/bullets/order", {
          params: { path: { item_id } },
          body: { ids },
        }),
      ),
  },
};

export function updateBullet(bullet_id: string, body: BulletUpdate) {
  return unwrap(
    api.PATCH("/bullets/{bullet_id}", {
      params: { path: { bullet_id } },
      body,
    }),
  );
}

export function removeBullet(bullet_id: string) {
  return unwrap(
    api.DELETE("/bullets/{bullet_id}", { params: { path: { bullet_id } } }),
  );
}

export function createProfile(body: ProfileCreate) {
  return unwrap(api.POST("/profiles", { body }));
}

export function updateProfile(profile_id: string, body: ProfileUpdate) {
  return unwrap(
    api.PATCH("/profiles/{profile_id}", {
      params: { path: { profile_id } },
      body,
    }),
  );
}
