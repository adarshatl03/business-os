import { expect, test } from "@playwright/test";

import { latestTokenFor } from "../log-tokens";

async function registerAndSignIn(
  page: import("@playwright/test").Page,
  email: string,
  password: string,
) {
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toContainText("verification email will be sent");
  const token = await latestTokenFor(email, "Use this verification token");
  await page.goto("/verify-email");
  await page.getByLabel("Verification token").fill(token);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("status")).toContainText("Email verified");
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/account$/);
}

test("builder can configure entity storage fields without form layout", async ({ page }) => {
  const password = "synthetic-pass-1";
  const ownerEmail = `studio-${Date.now()}@example.com`;
  const slug = `studio-${Date.now()}`;

  await registerAndSignIn(page, ownerEmail, password);
  await page.goto("/organizations");
  await page.getByLabel("Name").fill("Studio Org");
  await page.getByLabel("Slug").fill(slug);
  await page.getByRole("button", { name: "Create organization" }).click();
  await expect(page).toHaveURL(/\/organizations\/[0-9a-f-]+$/);
  await page.getByLabel("Member", { exact: true }).selectOption({ label: ownerEmail });
  await page.getByLabel("Role to assign").selectOption("builder");
  await page.getByRole("button", { name: "Review role assignment" }).click();
  await page.getByRole("button", { name: "Confirm role change" }).click();
  await expect(page.getByText(`Assigned builder to ${ownerEmail}.`)).toBeVisible();

  await page.getByRole("link", { name: "Applications" }).click();
  await expect(page.getByRole("heading", { name: "Applications", exact: true })).toBeVisible();
  await page.getByLabel("Application name").fill("Requests");
  await page.getByRole("button", { name: "Create application" }).click();
  await expect(page.getByRole("status")).toContainText("Application created.");
  await page.getByRole("link", { name: "Requests" }).click();
  await expect(page.getByRole("heading", { name: "Entities" })).toBeVisible();
  await page.getByLabel("Entity name").fill("Purchase request");
  await page.getByRole("button", { name: "Attach entity" }).click();
  await expect(page.getByRole("status")).toContainText("Entity attached.");
  await page.getByRole("link", { name: "Purchase request" }).click();
  await expect(page.getByRole("heading", { name: "Stored fields" })).toBeVisible();
  await expect(
    page.getByText("This list is the entity storage schema and field order. It is not a form layout."),
  ).toBeVisible();

  await page.getByLabel("New field label").fill("Title");
  await page.getByRole("button", { name: "Add field" }).click();
  await expect(page.getByRole("status")).toContainText("Field added.");
  await page.getByLabel("New field label").fill("Amount");
  await page.getByLabel("Field type").selectOption("currency");
  await page.getByRole("button", { name: "Add field" }).click();
  await expect(page.getByRole("button", { name: "Amount", exact: true })).toBeVisible();
  await page.getByLabel("New field label").fill("Photos");
  await page.getByLabel("Field type").selectOption("attachment");
  await page.getByLabel("Attachment kind").selectOption("image");
  await page.getByLabel("Max files").fill("3");
  await page.getByRole("button", { name: "Add field" }).click();
  await expect(page.getByRole("button", { name: "Photos", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Title", exact: true }).click();
  await page.getByLabel("Field label", { exact: true }).fill("Request title");
  await page.getByRole("button", { name: "Save field", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Field updated.");
  await expect(page.getByRole("button", { name: "Request title", exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Move Request title down" }).click();
  await expect(page.getByRole("status")).toContainText("Field order updated.");
  const fieldItems = page.getByRole("listitem");
  await expect(fieldItems.nth(0)).toContainText("Amount");
  await expect(fieldItems.nth(1)).toContainText("Request title");
});
