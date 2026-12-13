import { expect, test } from "@playwright/test";

import { api, resetDatabase } from "./api";

test.beforeEach(async () => {
  await resetDatabase();
});

test("builds a Master Profile that persists across reloads", async ({
  page,
}) => {
  await page.goto("/profile");

  await expect(
    page.getByRole("heading", { name: "Create your profile" }),
  ).toBeVisible();
  await page.getByLabel("Full name").fill("Ada Lovelace");
  await page.getByRole("button", { name: "Create profile" }).click();

  const contact = page.getByRole("form", { name: "Contact and summary" });
  await expect(contact.getByLabel("Full name")).toHaveValue("Ada Lovelace");
  await contact.getByLabel("Headline").fill("Backend engineer");
  await contact.getByLabel("Email").fill("ada@example.com");
  const saveContact = contact.getByRole("button", { name: "Save" });
  await saveContact.click();
  // Save is disabled again once nothing is left unsaved.
  await expect(saveContact).toBeDisabled();

  await page.getByRole("button", { name: "Add experience" }).click();
  const experience = page.getByRole("form", { name: "Add experience" });
  await experience.getByLabel("Title").fill("Software Engineer");
  await experience.getByLabel("Company").fill("Analytical Engines");
  await experience.getByLabel("Tags").fill("python");
  await experience.getByLabel("Tags").press("Enter");
  await experience.getByRole("button", { name: "Save" }).click();
  await expect(experience).toBeHidden();

  const bulletInput = page.getByLabel("New bullet for Software Engineer");
  await bulletInput.fill("Cut p95 latency by 40%");
  await bulletInput.press("Enter");
  await expect(bulletInput).toHaveValue("");

  await page.getByRole("button", { name: "Add skill" }).click();
  const skill = page.getByRole("form", { name: "Add skill" });
  await skill.getByLabel("Skill").fill("TypeScript");
  await skill.getByLabel("Category").fill("Languages");
  await skill.getByRole("button", { name: "Save" }).click();
  await expect(skill).toBeHidden();

  await page.reload();

  await expect(contact.getByLabel("Full name")).toHaveValue("Ada Lovelace");
  await expect(contact.getByLabel("Headline")).toHaveValue("Backend engineer");
  await expect(contact.getByLabel("Email")).toHaveValue("ada@example.com");

  const experiences = page.getByRole("list", { name: "Experience" });
  await expect(experiences.getByText("Software Engineer")).toBeVisible();
  await expect(experiences.getByText("Analytical Engines")).toBeVisible();
  await expect(experiences.getByText("python", { exact: true })).toBeVisible();
  await expect(
    page
      .getByRole("list", { name: "Bullets for Software Engineer" })
      .getByText("Cut p95 latency by 40%"),
  ).toBeVisible();

  const skills = page.getByRole("list", { name: "Skills" });
  await expect(skills.getByText("TypeScript")).toBeVisible();
  await expect(skills.getByText("Languages")).toBeVisible();
});

test("deletes an item after confirmation", async ({ page }) => {
  const { data: profile } = await api.POST("/profiles", {
    body: { full_name: "Ada Lovelace" },
  });
  if (!profile) throw new Error("Could not create profile");
  await api.POST("/profiles/{profile_id}/experiences", {
    params: { path: { profile_id: profile.id } },
    body: { title: "Software Engineer", company: "Analytical Engines" },
  });

  await page.goto("/profile");
  const experiences = page.getByRole("list", { name: "Experience" });
  await expect(experiences.getByText("Software Engineer")).toBeVisible();

  await page.getByRole("button", { name: "Delete Software Engineer" }).click();
  const confirm = page.getByRole("alertdialog");
  await expect(confirm).toContainText("This also deletes its bullets.");
  await confirm.getByRole("button", { name: "Delete" }).click();

  await expect(page.getByText("No experience yet.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("No experience yet.")).toBeVisible();
});
