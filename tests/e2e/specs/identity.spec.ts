import { expect, test } from "@playwright/test";

import { latestTokenFor } from "../log-tokens";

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
  const verificationToken = await latestTokenFor(
    email,
    "Use this verification token to activate your account.",
  );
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
