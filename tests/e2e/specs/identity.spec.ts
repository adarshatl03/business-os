import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

const API_LOG = "/tmp/businessos-e2e-api.log";

async function latestToken(marker: string): Promise<string> {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const log = readFileSync(API_LOG, "utf8");
    const index = log.lastIndexOf(marker);
    if (index >= 0) {
      const lines = log
        .slice(index)
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean);
      const token = lines[1];
      if (token && token.length >= 8) {
        return token;
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Could not find identity token after "${marker}"`);
}

test("identity screens register, verify, sign in and reject a revoked session", async ({
  page,
}) => {
  const email = `e2e-${Date.now()}@example.com`;
  const password = "synthetic-pass-1";

  await page.goto("/account");
  await expect(page).toHaveURL(/\/sign-in$/);

  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("status")).toContainText("verification email will be sent");

  await page.goto("/verify-email");
  const verificationToken = await latestToken("Use this verification token to activate your account.");
  await page.getByLabel("Verification token").fill(verificationToken);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("status")).toContainText("Email verified");

  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.getByText(email)).toBeVisible();

  await page.getByRole("button", { name: "Sign out of all devices" }).click();
  await expect(page).toHaveURL(/\/sign-in$/);

  await page.goto("/account");
  await expect(page).toHaveURL(/\/sign-in$/);
});
