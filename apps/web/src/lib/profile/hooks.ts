import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryKey,
} from "@tanstack/react-query";

import { $api } from "@/lib/api/query";

import type {
  Bullet,
  CustomSection,
  Item,
  Profile,
  ProfileItemKind,
} from "./types";

export function profileQuery(profileId: string) {
  return $api.queryOptions("get", "/profiles/{profile_id}", {
    params: { path: { profile_id: profileId } },
  });
}

export function useProfiles() {
  return $api.useQuery("get", "/profiles");
}

export function useProfile(profileId: string) {
  return useQuery(profileQuery(profileId));
}

// A mutation that refetches the profile once it settles.
export function useProfileMutation<TVars, TData = unknown>(
  profileId: string,
  mutationFn: (vars: TVars) => Promise<TData>,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: profileQuery(profileId).queryKey,
      }),
  });
}

export interface Lens<T> {
  get(profile: Profile): T[];
  set(profile: Profile, list: T[]): Profile;
}

export function itemsLens(kind: ProfileItemKind): Lens<Item> {
  return {
    get: (profile) => profile[kind],
    set: (profile, list) => ({ ...profile, [kind]: list }),
  };
}

export const customSectionsLens: Lens<CustomSection> = {
  get: (profile) => profile.custom_sections,
  set: (profile, custom_sections) => ({ ...profile, custom_sections }),
};

export function sectionItemsLens(sectionId: string): Lens<Item> {
  return {
    get: (profile) =>
      profile.custom_sections.find((s) => s.id === sectionId)?.items ?? [],
    set: (profile, items) => ({
      ...profile,
      custom_sections: profile.custom_sections.map((s) =>
        s.id === sectionId
          ? { ...s, items: items as Item<"custom_items">[] }
          : s,
      ),
    }),
  };
}

// The bullets of one item, inside whichever list holds that item.
export function bulletsLens(items: Lens<Item>, itemId: string): Lens<Bullet> {
  return {
    get: (profile) => {
      const item = items.get(profile).find((row) => row.id === itemId);
      return item && "bullets" in item ? item.bullets : [];
    },
    set: (profile, bullets) =>
      items.set(
        profile,
        items
          .get(profile)
          .map((row) => (row.id === itemId ? { ...row, bullets } : row)),
      ),
  };
}

// Shows the new order at once, and puts the old one back if the save fails.
export function useReorder<T extends { id: string }>(
  profileId: string,
  lens: Lens<T>,
  save: (ids: string[]) => Promise<unknown>,
) {
  const queryClient = useQueryClient();
  const queryKey: QueryKey = profileQuery(profileId).queryKey;
  return useMutation({
    mutationFn: (list: T[]) => save(list.map((row) => row.id)),
    onMutate: async (list) => {
      await queryClient.cancelQueries({ queryKey });
      const previous = queryClient.getQueryData<Profile>(queryKey);
      if (previous) {
        queryClient.setQueryData(queryKey, lens.set(previous, list));
      }
      return { previous };
    },
    onError: (_error, _list, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKey, context.previous);
      }
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });
}
