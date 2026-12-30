import { expect, test } from "@playwright/test";

test("synthetic shell validates and accepts a local preview", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "BusinessOS" })).toBeVisible();

  await page.getByRole("button", { name: "Preview control" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Enter at least 3 characters." })).toBeVisible();

  await page.getByLabel("Example field").fill("Synthetic office chairs");
  await page.getByLabel("Category").selectOption("office");
  await page.getByLabel("This is a synthetic preview").check();
  await page.getByRole("button", { name: "Preview control" }).click();

  await expect(page.getByRole("definition").filter({ hasText: "Synthetic office chairs" })).toBeVisible();
  await expect(page.getByText("office", { exact: true })).toBeVisible();
  await expect(page.getByText("yes", { exact: true })).toBeVisible();
});
