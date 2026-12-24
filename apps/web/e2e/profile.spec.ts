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

  await page.getByRole("button", { name: "Add volunteering role" }).click();
  const volunteering = page.getByRole("form", {
    name: "Add volunteering role",
  });
  await volunteering.getByLabel("Role").fill("Mentor");
  await volunteering.getByLabel("Organization").fill("Code Club");
  await volunteering.getByLabel("Start").fill("2021");
  await volunteering.getByRole("button", { name: "Save" }).click();
  await expect(volunteering).toBeHidden();

  const volunteerBullet = page.getByLabel("New bullet for Mentor");
  await volunteerBullet.fill("Taught Python to 30 students");
  await volunteerBullet.press("Enter");
  await expect(volunteerBullet).toHaveValue("");

  await page.getByRole("button", { name: "Add certification" }).click();
  const certification = page.getByRole("form", { name: "Add certification" });
  await certification.getByLabel("Name").fill("AWS Solutions Architect");
  await certification.getByLabel("Issued").fill("2024-06");
  await certification.getByLabel("Expires").fill("2023");
  await certification.getByRole("button", { name: "Save" }).click();
  await expect(
    certification.getByText("expires before it was issued"),
  ).toBeVisible();
  await certification.getByLabel("Expires").fill("2027-06");
  await certification.getByRole("button", { name: "Save" }).click();
  await expect(certification).toBeHidden();

  await page.getByRole("button", { name: "Add award" }).click();
  const award = page.getByRole("form", { name: "Add award" });
  await award.getByLabel("Title").fill("Dean's List");
  await award.getByLabel("Description").fill("Top 5% of the class");
  await award.getByRole("button", { name: "Save" }).click();
  await expect(award).toBeHidden();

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

  const volunteer = page.getByRole("list", { name: "Volunteering" });
  await expect(volunteer.getByText("Mentor", { exact: true })).toBeVisible();
  await expect(volunteer.getByText("Code Club · 2021 – ?")).toBeVisible();
  await expect(
    page
      .getByRole("list", { name: "Bullets for Mentor" })
      .getByText("Taught Python to 30 students"),
  ).toBeVisible();

  const certifications = page.getByRole("list", { name: "Certifications" });
  await expect(
    certifications.getByText("AWS Solutions Architect"),
  ).toBeVisible();
  await expect(certifications.getByText("2024-06")).toBeVisible();

  const awards = page.getByRole("list", { name: "Awards" });
  await expect(awards.getByText("Dean's List")).toBeVisible();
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

test("builds a custom section that persists across reloads", async ({
  page,
}) => {
  const { data: profile } = await api.POST("/profiles", {
    body: { full_name: "Ada Lovelace" },
  });
  if (!profile) throw new Error("Could not create profile");

  await page.goto("/profile");
  await page.getByRole("button", { name: "Add section" }).click();
  const addSection = page.getByRole("form", { name: "Add section" });
  await addSection.getByLabel("Title").fill("Papers");
  await addSection.getByRole("button", { name: "Save" }).click();
  await expect(addSection).toBeHidden();

  await page.getByRole("button", { name: "Rename section Papers" }).click();
  const rename = page.getByRole("form", { name: "Rename section" });
  await rename.getByLabel("Title").fill("Publications");
  await rename.getByRole("button", { name: "Save" }).click();
  await expect(rename).toBeHidden();

  const publications = page.getByRole("region", { name: "Publications" });
  await publications.getByRole("button", { name: "Add item" }).click();
  const item = page.getByRole("form", { name: "Add item" });
  await item.getByLabel(/^Title/).fill("Notes on the Analytical Engine");
  await item.getByLabel("Subtitle").fill("Scientific Memoirs");
  await item.getByLabel("Start").fill("1843");
  await item.getByRole("button", { name: "Save" }).click();
  await expect(item).toBeHidden();

  const bullet = page.getByLabel(
    "New bullet for Notes on the Analytical Engine",
  );
  await bullet.fill("First published algorithm");
  await bullet.press("Enter");
  await expect(bullet).toHaveValue("");

  await page.reload();

  await expect(
    publications.getByText("Notes on the Analytical Engine"),
  ).toBeVisible();
  await expect(
    publications.getByText("Scientific Memoirs · 1843 – ?"),
  ).toBeVisible();
  await expect(
    page
      .getByRole("list", {
        name: "Bullets for Notes on the Analytical Engine",
      })
      .getByText("First published algorithm"),
  ).toBeVisible();
});

test("reorders custom sections by keyboard", async ({ page }) => {
  const { data: profile } = await api.POST("/profiles", {
    body: { full_name: "Ada Lovelace" },
  });
  if (!profile) throw new Error("Could not create profile");
  const ids: string[] = [];
  for (const title of ["Publications", "Languages"]) {
    const { data } = await api.POST("/profiles/{profile_id}/custom-sections", {
      params: { path: { profile_id: profile.id } },
      body: { title },
    });
    if (!data) throw new Error(`Could not create ${title}`);
    ids.push(data.id);
  }

  await page.goto("/profile");
  const headings = page
    .getByRole("list", { name: "Custom sections" })
    .getByRole("heading", { level: 3 });
  await expect(headings).toHaveText(["Publications", "Languages"]);

  const handle = page.getByRole("button", {
    name: "Move section Publications",
  });
  // Waits for dnd-kit to register each key: the pickup, then the move.
  await handle.focus();
  await page.keyboard.press("Space");
  await expect(handle).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("ArrowDown");
  await expect(
    page.getByText(`was moved over droppable area ${ids[1]}.`),
  ).toBeAttached();
  await page.keyboard.press("Space");
  await expect(headings).toHaveText(["Languages", "Publications"]);

  await page.reload();
  await expect(headings).toHaveText(["Languages", "Publications"]);
});
