import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryKey,
} from "@tanstack/react-query";

import { $api } from "@/lib/api/query";

import type { BulletKind, ItemKind, Profile } from "./types";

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

interface Lens<T> {
  get(profile: Profile): T[];
  set(profile: Profile, list: T[]): Profile;
}

export function itemsLens<K extends ItemKind>(
  kind: K,
): Lens<Profile[K][number]> {
  return {
    get: (profile) => profile[kind],
    set: (profile, list) => ({ ...profile, [kind]: list }),
  };
}

export function bulletsLens(
  kind: BulletKind,
  itemId: string,
): Lens<Profile[BulletKind][number]["bullets"][number]> {
  return {
    get: (profile) =>
      profile[kind].find((item) => item.id === itemId)?.bullets ?? [],
    set: (profile, bullets) => ({
      ...profile,
      [kind]: profile[kind].map((item) =>
        item.id === itemId ? { ...item, bullets } : item,
      ),
    }),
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
