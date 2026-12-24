import { QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { createQueryClient } from "@/components/query-provider";
import { itemApi } from "@/lib/profile/api";
import { mockApi } from "@/test/api-mock";
import { makeBullet, makeExperience, makeProfile } from "@/test/fixtures";

import { bulletsLens, itemsLens, profileQuery, useReorder } from "./hooks";
import type { Profile } from "./types";

const profile = makeProfile({
  experiences: [makeExperience("a", "A"), makeExperience("b", "B")],
});

function setup() {
  const client = createQueryClient();
  client.setDefaultOptions({ mutations: { retry: false } });
  const key = profileQuery("p-1").queryKey;
  client.setQueryData(key, profile);
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const hook = renderHook(
    () =>
      useReorder("p-1", itemsLens("experiences"), (ids) =>
        itemApi.experiences.reorder("p-1", ids),
      ),
    { wrapper },
  );
  const titles = () =>
    client.getQueryData<Profile>(key)?.experiences.map((e) => e.title);
  return { hook, titles };
}

describe("useReorder", () => {
  it("sends the new id order and shows it at once", async () => {
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => (release = resolve));
    const { calls } = mockApi({
      "PUT /profiles/p-1/experiences/order": async () => {
        await gate;
        return Response.json([]);
      },
      "GET /profiles/p-1": () => Response.json(profile),
    });
    const { hook, titles } = setup();

    act(() => hook.result.current.mutate([...profile.experiences].reverse()));

    await waitFor(() => expect(titles()).toEqual(["B", "A"]));
    release();
    await waitFor(() => expect(hook.result.current.isSuccess).toBe(true));
    expect(calls[0]?.body).toEqual({ ids: ["b", "a"] });
  });

  it("puts the old order back when the save fails", async () => {
    mockApi({
      "PUT /profiles/p-1/experiences/order": () =>
        Response.json({ detail: "boom" }, { status: 500 }),
      "GET /profiles/p-1": () => Response.json(profile),
    });
    const { hook, titles } = setup();

    act(() => hook.result.current.mutate([...profile.experiences].reverse()));

    await waitFor(() => expect(hook.result.current.isError).toBe(true));
    expect(titles()).toEqual(["A", "B"]);
  });
});

describe("bulletsLens", () => {
  const withBullets = makeProfile({
    experiences: [
      makeExperience("a", "A", [makeBullet("x", "X"), makeBullet("y", "Y")]),
      makeExperience("b", "B"),
    ],
  });
  const lens = bulletsLens(itemsLens("experiences"), "a");

  it("reads the bullets of one item", () => {
    expect(lens.get(withBullets).map((b) => b.id)).toEqual(["x", "y"]);
    expect(
      bulletsLens(itemsLens("experiences"), "missing").get(withBullets),
    ).toEqual([]);
  });

  it("replaces them without touching the other items", () => {
    const next = lens.set(withBullets, [...lens.get(withBullets)].reverse());
    expect(next.experiences[0]?.bullets.map((b) => b.id)).toEqual(["y", "x"]);
    expect(next.experiences[1]).toBe(withBullets.experiences[1]);
    expect(withBullets.experiences[0]?.bullets.map((b) => b.id)).toEqual([
      "x",
      "y",
    ]);
  });
});
