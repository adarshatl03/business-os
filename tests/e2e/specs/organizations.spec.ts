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

test("organization screens create, switch, invite and accept membership", async ({
  browser,
}) => {
  const password = "synthetic-pass-1";
  const ownerEmail = `owner-${Date.now()}@example.com`;
  const memberEmail = `member-${Date.now()}@example.com`;
  const slug = `org-${Date.now()}`;

  const ownerContext = await browser.newContext();
  const ownerPage = await ownerContext.newPage();
  await registerAndSignIn(ownerPage, ownerEmail, password);

  await ownerPage.goto("/organizations");
  await expect(
    ownerPage.getByRole("heading", { name: "Organizations", exact: true }),
  ).toBeVisible();
  await ownerPage.getByLabel("Name").fill("Acme Tools");
  await ownerPage.getByLabel("Slug").fill(slug);
  await ownerPage.getByRole("button", { name: "Create organization" }).click();
  await expect(ownerPage).toHaveURL(/\/organizations\/[0-9a-f-]+$/);
  await expect(ownerPage.getByRole("heading", { name: "Members" })).toBeVisible();
  await ownerPage.getByLabel("Email").fill(memberEmail);
  await ownerPage.getByRole("button", { name: "Send invitation" }).click();
  await expect(ownerPage.getByRole("status")).toContainText("Invitation sent");
  await expect(ownerPage.getByRole("heading", { name: "Pending invitations" })).toBeVisible();
  await expect(ownerPage.getByText(`${memberEmail} · member`)).toBeVisible();

  const invitationId = await latestTokenFor(memberEmail, "Use this invitation ID and token", 1);
  const invitationToken = await latestTokenFor(memberEmail, "Use this invitation ID and token", 2);

  const memberContext = await browser.newContext();
  const memberPage = await memberContext.newPage();
  await registerAndSignIn(memberPage, memberEmail, password);
  await memberPage.goto("/invitations/accept");
  await memberPage.getByLabel("Invitation ID").fill(invitationId);
  await memberPage.getByLabel("Token").fill(invitationToken);
  await memberPage.getByRole("button", { name: "Accept invitation" }).click();
  await expect(memberPage).toHaveURL(/\/organizations\/[0-9a-f-]+$/);
  await expect(memberPage.getByText(memberEmail, { exact: true })).toBeVisible();
  await expect(memberPage.getByRole("heading", { name: "Settings" })).toBeVisible();
  await expect(memberPage.getByText("Only an owner can change organization settings.")).toBeVisible();
  await expect(memberPage.getByRole("button", { name: "Save settings" })).toHaveCount(0);
  await expect(memberPage.getByRole("button", { name: "Send invitation" })).toHaveCount(0);
  await expect(memberPage.getByRole("heading", { name: "Pending invitations" })).toHaveCount(0);
  await expect(memberPage.getByRole("heading", { name: "Transfer ownership" })).toHaveCount(0);

  await ownerPage.reload();
  await expect(ownerPage.getByLabel("New owner")).toBeVisible();
  await ownerPage.getByLabel("New owner").selectOption({ label: memberEmail });
  await ownerPage.getByLabel("Password", { exact: true }).fill(password);
  await ownerPage.getByRole("button", { name: "Transfer ownership" }).click();
  await expect(ownerPage.getByRole("status")).toContainText("Ownership transferred");
  await expect(ownerPage.getByLabel(`Role for ${ownerEmail}`)).toHaveValue("member");
  await expect(ownerPage.getByLabel(`Role for ${memberEmail}`)).toHaveValue("owner");

  await memberPage.reload();
  await expect(memberPage.getByLabel(`Role for ${memberEmail}`)).toHaveValue("owner");
  await memberPage.getByLabel(`Role for ${memberEmail}`).selectOption("member");
  await expect(memberPage.getByText("The last owner cannot be demoted.")).toBeVisible();

  await memberPage.getByLabel("Confirm password").fill(password);
  await memberPage.getByRole("button", { name: "Close organization" }).click();
  await expect(memberPage.getByText("Organization closing.")).toBeVisible();
  await expect(memberPage.getByText("This organization is closing.")).toBeVisible();
  await memberPage.getByLabel("Export password").fill(password);
  await memberPage.getByRole("button", { name: "Export metadata" }).click();
  await expect(memberPage.getByText("Tenant metadata exported.")).toBeVisible();
  await memberPage.getByLabel("Deletion password").fill(password);
  await memberPage.getByRole("button", { name: "Request deletion" }).click();
  await expect(memberPage.getByText("Deletion requested.")).toBeVisible();
  await expect(memberPage.getByText("A deletion request is pending.")).toBeVisible();
  await memberPage.getByLabel("Confirm password").fill(password);
  await memberPage.getByRole("button", { name: "Reopen organization" }).click();
  await expect(memberPage.getByText("Organization reopened.")).toBeVisible();

  const organizationUrl = memberPage.url();
  await memberPage.getByRole("button", { name: `Remove ${ownerEmail}` }).click();
  await expect(memberPage.getByRole("status")).toContainText("Member removed");
  await expect(memberPage.getByText(ownerEmail, { exact: true })).toHaveCount(0);
  await ownerPage.goto(organizationUrl);
  await expect(ownerPage.getByText("Organization not found.")).toBeVisible();
  await expect(ownerPage.getByRole("heading", { name: "Settings" })).toHaveCount(0);
  await expect(ownerPage.getByRole("button", { name: "Save settings" })).toHaveCount(0);

  await ownerContext.close();
  await memberContext.close();
});
