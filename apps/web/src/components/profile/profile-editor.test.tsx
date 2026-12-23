import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Profile } from "@/lib/profile/types";
import { mockApi, validationError } from "@/test/api-mock";
import {
  makeBullet,
  makeExperience,
  makeProfile,
  makeVolunteering,
} from "@/test/fixtures";
import { renderWithQuery } from "@/test/render";

import { ProfileEditor } from "./profile-editor";

// Serves one profile and lets each test add routes.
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

describe("ProfileEditor", () => {
  it("creates a profile when there is none", async () => {
    const user = userEvent.setup();
    let created = false;
    const { calls } = mockApi({
      "GET /profiles": () =>
        Response.json(created ? [makeProfile({ full_name: "Grace" })] : []),
      "POST /profiles": () => {
        created = true;
        return Response.json(makeProfile({ full_name: "Grace" }), {
          status: 201,
        });
      },
      "GET /profiles/p-1": () =>
        Response.json(makeProfile({ full_name: "Grace" })),
    });
    renderWithQuery(<ProfileEditor />);

    await user.type(await screen.findByLabelText("Full name"), "  Grace ");
    await user.click(screen.getByRole("button", { name: "Create profile" }));

    expect(
      await screen.findByRole("form", { name: "Contact and summary" }),
    ).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      full_name: "Grace",
    });
  });

  it("saves contact fields, sending cleared fields as null", async () => {
    const user = userEvent.setup();
    const profile = makeProfile();
    const { calls } = serveProfile(profile, {
      "PATCH /profiles/p-1": () => Response.json(profile),
    });
    renderWithQuery(<ProfileEditor />);

    const form = await screen.findByRole("form", {
      name: "Contact and summary",
    });
    await user.clear(within(form).getByLabelText("Email"));
    await user.type(within(form).getByLabelText("Headline"), "Engineer");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(calls.some((c) => c.method === "PATCH")).toBe(true),
    );
    expect(calls.find((c) => c.method === "PATCH")?.body).toMatchObject({
      full_name: "Ada Lovelace",
      headline: "Engineer",
      email: null,
      links: [],
    });
  });

  it("shows a 422 from the API next to its field", async () => {
    const user = userEvent.setup();
    serveProfile(makeProfile(), {
      "PATCH /profiles/p-1": () =>
        validationError("email", "value is not a valid email"),
    });
    renderWithQuery(<ProfileEditor />);

    const form = await screen.findByRole("form", {
      name: "Contact and summary",
    });
    await user.type(within(form).getByLabelText("Phone"), "555");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    expect(
      await within(form).findByText("value is not a valid email"),
    ).toBeInTheDocument();
    expect(within(form).getByLabelText("Email")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
  });

  it("adds an experience, clearing the end date when it is current", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(makeProfile(), {
      "POST /profiles/p-1/experiences": () =>
        Response.json(makeExperience("exp-1", "Engineer"), { status: 201 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Add experience" }),
    );
    const form = await screen.findByRole("form", { name: "Add experience" });
    await user.type(within(form).getByLabelText(/^Title/), "Engineer");
    await user.type(within(form).getByLabelText(/^Company/), "Acme");
    await user.type(within(form).getByLabelText("Start"), "2022-01");
    await user.type(within(form).getByLabelText("End"), "2023-05");

    await user.click(
      within(form).getByRole("checkbox", { name: "I am currently here" }),
    );
    expect(within(form).getByLabelText("End")).toBeDisabled();
    expect(within(form).getByLabelText("End")).toHaveValue("");

    await user.type(within(form).getByLabelText("Tags"), "backend{Enter}");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(
        screen.queryByRole("form", { name: "Add experience" }),
      ).not.toBeInTheDocument(),
    );
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      title: "Engineer",
      company: "Acme",
      location: null,
      start_date: "2022-01",
      end_date: null,
      is_current: true,
      tags: ["backend"],
    });
  });

  it("blocks a malformed date before calling the API", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(makeProfile());
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Add experience" }),
    );
    const form = await screen.findByRole("form", { name: "Add experience" });
    await user.type(within(form).getByLabelText("Start"), "Jan 2022");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    expect(within(form).getByText("Title is required")).toBeInTheDocument();
    expect(within(form).getByText("Use YYYY or YYYY-MM")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("adds a certification and shows the API's expiry error", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(makeProfile(), {
      "POST /profiles/p-1/certifications": () =>
        validationError("expiry_date", "expires before it was issued"),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Add certification" }),
    );
    const form = await screen.findByRole("form", {
      name: "Add certification",
    });
    expect(
      within(form).queryByRole("checkbox", { name: "I am currently here" }),
    ).not.toBeInTheDocument();
    await user.type(within(form).getByLabelText(/^Name/), "AWS SA");
    await user.type(within(form).getByLabelText("Issued"), "2024-06");
    await user.type(within(form).getByLabelText("Expires"), "2023");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    expect(
      await within(form).findByText("expires before it was issued"),
    ).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      name: "AWS SA",
      issuer: null,
      issue_date: "2024-06",
      expiry_date: "2023",
      credential_id: null,
      url: null,
      tags: [],
    });
  });

  it("adds an award with a description", async () => {
    const user = userEvent.setup();
    const { calls } = serveProfile(makeProfile(), {
      "POST /profiles/p-1/awards": (body) =>
        Response.json(body, { status: 201 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(await screen.findByRole("button", { name: "Add award" }));
    const form = await screen.findByRole("form", { name: "Add award" });
    await user.type(within(form).getByLabelText(/^Title/), "Dean's List");
    await user.type(within(form).getByLabelText("Description"), "Top 5%");
    await user.click(within(form).getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(calls.find((c) => c.method === "POST")?.body).toEqual({
        title: "Dean's List",
        issuer: null,
        date: null,
        description: "Top 5%",
        tags: [],
      }),
    );
  });

  it("adds a bullet to a volunteering role", async () => {
    const user = userEvent.setup();
    const profile = makeProfile({
      volunteering: [makeVolunteering("vol-1", "Mentor")],
    });
    const { calls } = serveProfile(profile, {
      "POST /volunteering/vol-1/bullets": () =>
        Response.json(makeBullet("b-1", "Taught Python"), { status: 201 }),
    });
    renderWithQuery(<ProfileEditor />);

    const list = await screen.findByRole("list", { name: "Volunteering" });
    expect(within(list).getByText("Code Club · 2021 – 2022")).toBeVisible();
    await user.type(
      screen.getByLabelText("New bullet for Mentor"),
      "Taught Python{Enter}",
    );

    await waitFor(() =>
      expect(
        calls.find((c) => c.path === "/volunteering/vol-1/bullets")?.body,
      ).toEqual({ text: "Taught Python" }),
    );
  });

  it("adds a bullet to an item with Enter", async () => {
    const user = userEvent.setup();
    const profile = makeProfile({
      experiences: [makeExperience("exp-1", "Engineer")],
    });
    const { calls } = serveProfile(profile, {
      "POST /experiences/exp-1/bullets": () =>
        Response.json(makeBullet("b-1", "Shipped it"), { status: 201 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.type(
      await screen.findByLabelText("New bullet for Engineer"),
      "Shipped it{Enter}",
    );

    await waitFor(() =>
      expect(calls.find((c) => c.method === "POST")?.body).toEqual({
        text: "Shipped it",
      }),
    );
  });

  it("edits a bullet inline and saves on Enter", async () => {
    const user = userEvent.setup();
    const profile = makeProfile({
      experiences: [
        makeExperience("exp-1", "Engineer", [makeBullet("b-1", "Old text")]),
      ],
    });
    const { calls } = serveProfile(profile, {
      "PATCH /bullets/b-1": () => Response.json(makeBullet("b-1", "New text")),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Edit bullet: Old text" }),
    );
    const text = screen.getByLabelText("Bullet text");
    await user.clear(text);
    await user.type(text, "New text{Enter}");

    await waitFor(() =>
      expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({
        text: "New text",
        tags: [],
      }),
    );
  });

  it("deletes an item after confirmation", async () => {
    const user = userEvent.setup();
    const profile = makeProfile({
      experiences: [makeExperience("exp-1", "Engineer")],
    });
    const { calls } = serveProfile(profile, {
      "DELETE /experiences/exp-1": () => new Response(null, { status: 204 }),
    });
    renderWithQuery(<ProfileEditor />);

    await user.click(
      await screen.findByRole("button", { name: "Delete Engineer" }),
    );
    expect(calls.some((c) => c.method === "DELETE")).toBe(false);
    await user.click(await screen.findByRole("button", { name: "Delete" }));

    await waitFor(() =>
      expect(calls.some((c) => c.method === "DELETE")).toBe(true),
    );
  });
});
