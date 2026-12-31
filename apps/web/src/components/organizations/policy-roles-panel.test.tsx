import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { PolicyRolesPanel } from "./policy-roles-panel";

const members = [
  { id: "mem-owner", email: "owner@example.com", role: "owner" as const, status: "active" },
  { id: "mem-member", email: "member@example.com", role: "member" as const, status: "active" },
];

describe("PolicyRolesPanel", () => {
  it("confirms a role assignment and shows effective access", async () => {
    let memberRoles = [{ id: "role-employee", key: "employee", name: "Employee", isSystem: true }];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/organizations/org-1/roles")) {
        return {
          ok: true,
          json: async () => ({
            roles: [
              { id: "role-owner", key: "owner", name: "Owner", isSystem: true },
              { id: "role-builder", key: "builder", name: "Builder", isSystem: true },
              { id: "role-employee", key: "employee", name: "Employee", isSystem: true },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/members/mem-owner/roles") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            membershipId: "mem-owner",
            roles: [{ id: "role-owner", key: "owner", name: "Owner", isSystem: true }],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/members/mem-member/roles") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ membershipId: "mem-member", roles: memberRoles, requestId: "web" }),
        };
      }
      if (url.endsWith("/members/mem-member/roles") && init?.method === "POST") {
        memberRoles = [
          { id: "role-employee", key: "employee", name: "Employee", isSystem: true },
          { id: "role-builder", key: "builder", name: "Builder", isSystem: true },
        ];
        return {
          ok: true,
          json: async () => ({
            membershipId: "mem-member",
            roles: memberRoles,
            requestId: "web",
          }),
        };
      }
      throw new Error(`Unexpected request: ${url}`);
    });
    vi.stubGlobal("fetch", fetchImpl);
    const onStatus = vi.fn();

    render(
      <PolicyRolesPanel
        organizationId="org-1"
        members={members}
        canWrite
        onStatus={onStatus}
        onError={() => undefined}
      />,
    );

    expect(await screen.findByRole("heading", { name: "Policy roles" })).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("Member"), "mem-member");
    expect(screen.getByText("Assigned roles for member@example.com: Employee")).toBeVisible();
    expect(screen.getByText("Create records")).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("Role to assign"), "builder");
    await userEvent.click(screen.getByRole("button", { name: "Review role assignment" }));
    expect(screen.getByText("Confirm assign of builder for member@example.com?")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Confirm role change" }));
    expect(
      await screen.findByText("Assigned roles for member@example.com: Employee, Builder"),
    ).toBeVisible();
    expect(screen.getByText("Publish applications")).toBeVisible();
    expect(onStatus).toHaveBeenCalledWith("Assigned builder to member@example.com.");
  });
});
