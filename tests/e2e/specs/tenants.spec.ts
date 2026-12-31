import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

const API_LOG = "/tmp/businessos-e2e-api.log";

async function latestTokenFor(email: string, marker: string, tokenLine = 1): Promise<string> {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const log = readFileSync(API_LOG, "utf8");
    const recipient = `To: ${email}`;
    const recipientIndex = log.lastIndexOf(recipient);
    if (recipientIndex >= 0) {
      const slice = log.slice(recipientIndex);
      const markerIndex = slice.indexOf(marker);
      if (markerIndex >= 0) {
        const lines = slice
          .slice(markerIndex)
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter(Boolean);
        const token = lines[tokenLine];
        if (token && token.length >= 8) {
          return token;
        }
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Could not find token for ${email} after "${marker}"`);
}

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

test("two tenants with the same label cannot see or open each other's organization", async ({
  browser,
}) => {
  const password = "synthetic-pass-1";
  const stamp = Date.now();
  const ownerA = `tenant-a-${stamp}@example.com`;
  const ownerB = `tenant-b-${stamp}@example.com`;

  const contextA = await browser.newContext();
  const contextB = await browser.newContext();
  const pageA = await contextA.newPage();
  const pageB = await contextB.newPage();
  await registerAndSignIn(pageA, ownerA, password);
  await registerAndSignIn(pageB, ownerB, password);

  await pageA.goto("/organizations");
  await pageA.getByLabel("Name").fill("Shared Label");
  await pageA.getByLabel("Slug").fill(`tenant-a-${stamp}`);
  await pageA.getByRole("button", { name: "Create organization" }).click();
  await expect(pageA).toHaveURL(/\/organizations\/[0-9a-f-]+$/);
  const orgAUrl = pageA.url();

  await pageB.goto("/organizations");
  await pageB.getByLabel("Name").fill("Shared Label");
  await pageB.getByLabel("Slug").fill(`tenant-b-${stamp}`);
  await pageB.getByRole("button", { name: "Create organization" }).click();
  await expect(pageB).toHaveURL(/\/organizations\/[0-9a-f-]+$/);
  const orgBUrl = pageB.url();
  const orgBId = orgBUrl.split("/").pop();

  await pageA.goto("/organizations");
  await expect(pageA.getByText(`tenant-a-${stamp}`)).toBeVisible();
  await expect(pageA.getByText(`tenant-b-${stamp}`)).toHaveCount(0);

  await pageA.goto(`/organizations/${orgBId}`);
  await expect(pageA.getByText("Organization not found.")).toBeVisible();
  await expect(pageA.getByRole("heading", { name: "Settings" })).toHaveCount(0);
  await expect(pageA.getByRole("button", { name: "Save settings" })).toHaveCount(0);
  await expect(pageA.getByRole("heading", { name: "Members" })).toHaveCount(0);
  await expect(pageA.getByText(ownerB)).toHaveCount(0);

  await pageA.goto("/organizations/00000000-0000-4000-8000-000000000099");
  await expect(pageA.getByText("Organization not found.")).toBeVisible();
  await expect(pageA.getByRole("heading", { name: "Settings" })).toHaveCount(0);
  await expect(pageA.getByRole("button", { name: "Save settings" })).toHaveCount(0);

  await pageB.goto(orgAUrl);
  await expect(pageB.getByText("Organization not found.")).toBeVisible();
  await expect(pageB.getByRole("heading", { name: "Settings" })).toHaveCount(0);
  await expect(pageB.getByRole("button", { name: "Save settings" })).toHaveCount(0);
  await expect(pageB.getByText(ownerA)).toHaveCount(0);

  await contextA.close();
  await contextB.close();
});
