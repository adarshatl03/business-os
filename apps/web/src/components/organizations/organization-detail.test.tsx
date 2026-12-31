import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { OrganizationDetail } from "./organization-detail";

const owner = {
  id: "user-owner",
  email: "owner@example.com",
  state: "active",
  mfaEnabled: false,
  privileged: false,
  mfaEnrollmentRequired: false,
};

const member = {
  id: "user-member",
  email: "member@example.com",
  state: "active",
  mfaEnabled: false,
  privileged: false,
  mfaEnrollmentRequired: false,
};

const policyCatalog = [
  { id: "role-owner", key: "owner", name: "Owner", isSystem: true },
  { id: "role-builder", key: "builder", name: "Builder", isSystem: true },
  { id: "role-manager", key: "manager", name: "Manager", isSystem: true },
  { id: "role-employee", key: "employee", name: "Employee", isSystem: true },
  { id: "role-auditor", key: "auditor", name: "Auditor", isSystem: true },
];

function policyRoleResponse(url: string, init?: RequestInit) {
  if (init?.method && init.method !== "GET") {
    return null;
  }
  if (url.endsWith("/organizations/org-1/roles")) {
    return {
      ok: true,
      json: async () => ({ roles: policyCatalog, requestId: "web" }),
    };
  }
  const match = url.match(/\/members\/([^/]+)\/roles$/);
  if (!match) {
    return null;
  }
  const roles =
    match[1] === "mem-owner"
      ? [policyCatalog[0]]
      : [{ id: "role-employee", key: "employee", name: "Employee", isSystem: true }];
  return {
    ok: true,
    json: async () => ({ membershipId: match[1], roles, requestId: "web" }),
  };
}

describe("OrganizationDetail", () => {
  it("shows a transfer error from the API", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const policyRoles = policyRoleResponse(url, init);
      if (policyRoles) {
        return policyRoles;
      }
      if (url.endsWith("/switch") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({ organization: {}, membership: {}, requestId: "web" }),
        };
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/members") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            members: [
              {
                id: "mem-owner",
                email: "owner@example.com",
                role: "owner",
                status: "active",
              },
              {
                id: "mem-member",
                email: "member@example.com",
                role: "member",
                status: "active",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/invitations") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ invitations: [], requestId: "web" }),
        };
      }
      if (url.endsWith("/transfer-owner") && init?.method === "POST") {
        return {
          ok: false,
          status: 400,
          json: async () => ({
            error: {
              code: "VALIDATION_FAILED",
              message: "Please correct the highlighted fields.",
              requestId: "web",
              fields: [{ field: "password", message: "Reauthentication failed." }],
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          organization: {
            id: "org-1",
            slug: "acme",
            name: "Acme Tools",
            timezone: "UTC",
            status: "active",
            policyRevision: 1,
            lastMetadataExportedAt: null,
            pendingDeletionRequestId: null,
          },
          requestId: "web",
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationDetail organizationId="org-1" sessionUser={owner} />);
    expect(await screen.findByRole("heading", { name: "Transfer ownership" })).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("New owner"), "mem-member");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Transfer ownership" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Reauthentication failed.");
  });

  it("shows a remove-member error from the API", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const policyRoles = policyRoleResponse(url, init);
      if (policyRoles) {
        return policyRoles;
      }
      if (url.endsWith("/switch") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({ organization: {}, membership: {}, requestId: "web" }),
        };
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/members") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            members: [
              {
                id: "mem-owner",
                email: "owner@example.com",
                role: "owner",
                status: "active",
              },
              {
                id: "mem-member",
                email: "member@example.com",
                role: "member",
                status: "active",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/invitations") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ invitations: [], requestId: "web" }),
        };
      }
      if (url.includes("/members/mem-member") && init?.method === "DELETE") {
        return {
          ok: false,
          status: 400,
          json: async () => ({
            error: {
              code: "VALIDATION_FAILED",
              message: "Please correct the highlighted fields.",
              requestId: "web",
              fields: [{ field: "membership", message: "Member not found." }],
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          organization: {
            id: "org-1",
            slug: "acme",
            name: "Acme Tools",
            timezone: "UTC",
            status: "active",
            policyRevision: 1,
            lastMetadataExportedAt: null,
            pendingDeletionRequestId: null,
          },
          requestId: "web",
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationDetail organizationId="org-1" sessionUser={owner} />);
    expect(await screen.findByRole("button", { name: "Remove member@example.com" })).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Remove member@example.com" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Member not found.");
  });

  it("shows a deletion-request error from the API", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const policyRoles = policyRoleResponse(url, init);
      if (policyRoles) {
        return policyRoles;
      }
      if (url.endsWith("/switch") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({ organization: {}, membership: {}, requestId: "web" }),
        };
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/members") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            members: [
              {
                id: "mem-owner",
                email: "owner@example.com",
                role: "owner",
                status: "active",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/invitations") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ invitations: [], requestId: "web" }),
        };
      }
      if (url.endsWith("/deletion-requests") && init?.method === "POST") {
        return {
          ok: false,
          status: 400,
          json: async () => ({
            error: {
              code: "VALIDATION_FAILED",
              message: "Please correct the highlighted fields.",
              requestId: "web",
              fields: [
                {
                  field: "export",
                  message: "Export tenant metadata before requesting deletion.",
                },
              ],
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          organization: {
            id: "org-1",
            slug: "acme",
            name: "Acme Tools",
            timezone: "UTC",
            status: "closing",
            policyRevision: 2,
            lastMetadataExportedAt: null,
            pendingDeletionRequestId: null,
          },
          requestId: "web",
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationDetail organizationId="org-1" sessionUser={owner} />);
    expect(await screen.findByRole("heading", { name: "Request deletion" })).toBeVisible();
    await userEvent.type(screen.getByLabelText("Deletion password"), "synthetic-pass-1");
    await userEvent.click(screen.getByRole("button", { name: "Request deletion" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Export tenant metadata before requesting deletion.",
    );
  });

  it("hides owner controls from members", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const policyRoles = policyRoleResponse(url, init);
      if (policyRoles) {
        return policyRoles;
      }
      if (url.endsWith("/switch") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({ organization: {}, membership: {}, requestId: "web" }),
        };
      }
      if (url.endsWith("/members") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            members: [
              {
                id: "mem-owner",
                email: "owner@example.com",
                role: "owner",
                status: "active",
              },
              {
                id: "mem-member",
                email: "member@example.com",
                role: "member",
                status: "active",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/invitations") && (!init || init.method === undefined)) {
        throw new Error("Members must not list pending invitations.");
      }
      return {
        ok: true,
        json: async () => ({
          organization: {
            id: "org-1",
            slug: "acme",
            name: "Acme Tools",
            timezone: "UTC",
            status: "active",
            policyRevision: 1,
            lastMetadataExportedAt: null,
            pendingDeletionRequestId: null,
          },
          requestId: "web",
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationDetail organizationId="org-1" sessionUser={member} />);
    expect(
      await screen.findByText("Only an owner can change organization settings."),
    ).toBeVisible();
    expect(screen.getByRole("heading", { name: "Settings" })).toBeVisible();
    expect(screen.getByText("Acme Tools")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Save settings" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Send invitation" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Invite member" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Pending invitations" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Transfer ownership" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Policy roles" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Remove owner@example.com" }),
    ).not.toBeInTheDocument();
    expect(screen.getByLabelText("Role for member@example.com")).toBeDisabled();
  });

  it("hides organization forms after a not-found load", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const policyRoles = policyRoleResponse(url, init);
      if (policyRoles) {
        return policyRoles;
      }
      if (url.endsWith("/switch") && init?.method === "POST") {
        return {
          ok: false,
          status: 404,
          json: async () => ({
            error: {
              code: "NOT_FOUND",
              message: "Organization not found.",
              requestId: "web",
            },
          }),
        };
      }
      return {
        ok: false,
        status: 404,
        json: async () => ({
          error: {
            code: "NOT_FOUND",
            message: "Organization not found.",
            requestId: "web",
          },
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationDetail organizationId="org-missing" sessionUser={owner} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Organization not found.");
    expect(screen.queryByRole("heading", { name: "Settings" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save settings" })).not.toBeInTheDocument();
  });

  it("lists pending invitations and revokes one", async () => {
    let pending = [
      {
        id: "inv-1",
        email: "invitee@example.com",
        role: "member",
        status: "pending",
        expiresAt: "2026-12-31T00:00:00Z",
      },
    ];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const policyRoles = policyRoleResponse(url, init);
      if (policyRoles) {
        return policyRoles;
      }
      if (url.endsWith("/switch") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({ organization: {}, membership: {}, requestId: "web" }),
        };
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/members") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            members: [
              {
                id: "mem-owner",
                email: "owner@example.com",
                role: "owner",
                status: "active",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/invitations") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ invitations: pending, requestId: "web" }),
        };
      }
      if (url.endsWith("/invitations/inv-1/revoke") && init?.method === "POST") {
        pending = [];
        return {
          ok: true,
          json: async () => ({
            invitation: {
              id: "inv-1",
              email: "invitee@example.com",
              role: "member",
              status: "revoked",
              expiresAt: "2026-12-31T00:00:00Z",
            },
            requestId: "web",
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          organization: {
            id: "org-1",
            slug: "acme",
            name: "Acme Tools",
            timezone: "UTC",
            status: "active",
            policyRevision: 1,
            lastMetadataExportedAt: null,
            pendingDeletionRequestId: null,
          },
          requestId: "web",
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationDetail organizationId="org-1" sessionUser={owner} />);
    expect(await screen.findByText("invitee@example.com · member")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Revoke invitee@example.com" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Invitation revoked.");
    expect(screen.getByText("No pending invitations.")).toBeVisible();
  });
});
