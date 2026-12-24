import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Profile } from "@/lib/profile/types";
import { mockApi, validationError } from "@/test/api-mock";
import {
  makeBullet,
  makeCustomItem,
  makeCustomSection,
  makeProfile,
} from "@/test/fixtures";
import { renderWithQuery } from "@/test/render";

import { ProfileEditor } from "./profile-editor";

function serveProfile(
  profile: Profile,
  routes: Parameters<typeof mockApi>[0] = {},
) {
  return mockApi({
    "GET /profiles": () => Response.json([profile]),
    "GET /profiles/p-1": () => Response.json(profile),
    ...routes,
  });
}

const twoSections = makeProfile({
  custom_sections: [
    makeCustomSection("cs-1", "Publications", [
      makeCustomItem("ci-1", "On Engines"),
    ]),
    makeCustomSection("cs-2", "Talks"),
  ],
});

describe("CustomSections", () => {
  it("adds a section, requiring a title", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(makeProfile(), {
      "POST /profiles/p-1/custom-sections": () =>
        Response.json(makeCustomSection("cs-1", "Languages"), { status: 201 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Add section" }),
    );
    const form = await screen.findByRole("form", { name: "Add section" });
    await user.click(within(form).getByRole("button", { name: "Save" }));
    expect(within(form).getByText("Title is required")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await user.type(within(form).getByLabelText(/^Title/), " Languages ");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(
        screen.queryByRole("form", { name: "Add section" }),
      ).not.toBeInTheDocument(),
    );
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      title: "Languages",
    });
  });

  it("shows each section with its own items", async () => {
    serveProfile(twoSections);
    renderWithQuery(<ProfileEditor />);

    const publications = await screen.findByRole("region", {
      name: "Publications",
    });
    expect(
      within(publications).getByRole("list", { name: "Publications" }),
    ).toHaveTextContent("On Engines");
    const talks = screen.getByRole("region", { name: "Talks" });
    expect(within(talks).getByText("No talks yet.")).toBeInTheDocument();
  });

  it("renames a section and shows an API error on the field", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(twoSections, {
      "PATCH /custom-sections/cs-2": () => validationError("title", "too long"),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Rename section Talks" }),
    );
    const form = await screen.findByRole("form", { name: "Rename section" });
    const title = within(form).getByLabelText(/^Title/);
    expect(title).toHaveValue("Talks");
    await user.clear(title);
    await user.type(title, "Conference talks");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    expect(await within(form).findByText("too long")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({
      title: "Conference talks",
    });
  });

  it("deletes a section after warning about its items", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(twoSections, {
      "DELETE /custom-sections/cs-1": () => new Response(null, { status: 204 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", {
        name: "Delete section Publications",
      }),
    );
    const confirm = screen.getByRole("alertdialog");
    expect(confirm).toHaveTextContent(
      "This also deletes its items and their bullets.",
    );
    await user.click(within(confirm).getByRole("button", { name: "Delete" }));

    await waitFor(() =>
      expect(calls.some((c) => c.method === "DELETE")).toBe(true),
    );
    expect(calls.find((c) => c.method === "DELETE")?.path).toBe(
      "/custom-sections/cs-1",
    );
  });

  it("adds an item to the section it was added from", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(twoSections, {
      "POST /custom-sections/cs-2/items": () =>
        Response.json(makeCustomItem("ci-2", "PyCon", [], "cs-2"), {
          status: 201,
        }),
    });
    renderWithQuery(<ProfileEditor />);

    const talks = await screen.findByRole("region", { name: "Talks" });
    await user.click(within(talks).getByRole("button", { name: "Add item" }));
    const form = await screen.findByRole("form", { name: "Add item" });
    await user.type(within(form).getByLabelText(/^Title/), "PyCon");
    await user.type(within(form).getByLabelText("Subtitle"), "Keynote");
    await user.type(within(form).getByLabelText("Start"), "2024-05");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(calls.find((c) => c.method === "POST")?.body).toEqual({
        title: "PyCon",
        subtitle: "Keynote",
        location: null,
        url: null,
        start_date: "2024-05",
        end_date: null,
        is_current: false,
        tags: [],
      }),
    );
    expect(calls.find((c) => c.method === "POST")?.path).toBe(
      "/custom-sections/cs-2/items",
    );
  });

  it("adds a bullet to a custom item", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(twoSections, {
      "POST /custom-items/ci-1/bullets": () =>
        Response.json(makeBullet("b-1", "Cited 40 times"), { status: 201 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.type(
      await screen.findByLabelText("New bullet for On Engines"),
      "Cited 40 times{Enter}",
    );

    await waitFor(() =>
      expect(
        calls.find((c) => c.path === "/custom-items/ci-1/bullets")?.body,
      ).toEqual({ text: "Cited 40 times" }),
    );
  });
});
