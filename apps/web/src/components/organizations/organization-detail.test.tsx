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

describe("OrganizationDetail", () => {
  it("shows a transfer error from the API", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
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
});
