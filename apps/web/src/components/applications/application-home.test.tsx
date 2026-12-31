import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApplicationHome } from "./application-home";

describe("ApplicationHome", () => {
  it("explains missing builder access", async () => {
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
      return {
        ok: false,
        status: 403,
        json: async () => ({
          error: {
            code: "FORBIDDEN",
            message: "You do not have permission to perform this action.",
            requestId: "web",
          },
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<ApplicationHome organizationId="org-1" />);
    expect(
      await screen.findByText("Application configuration requires the builder role."),
    ).toBeVisible();
    expect(
      screen.getByText("Assign the builder role to configure applications and entities."),
    ).toBeVisible();
  });

  it("creates an application after listing", async () => {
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
      if (url.endsWith("/applications") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ applications: [], requestId: "web" }),
        };
      }
      if (url.endsWith("/applications") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({
            application: {
              id: "app-1",
              organizationId: "org-1",
              workspaceId: "ws-1",
              name: "Requests",
              slug: "requests",
              description: "",
              icon: "",
              status: "draft",
              draftRevision: 1,
              activeVersionId: null,
            },
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<ApplicationHome organizationId="org-1" />);
    expect(
      await screen.findByText(
        "No applications yet. Create one to define entities and stored fields.",
      ),
    ).toBeVisible();
    await userEvent.type(screen.getByLabelText("Application name"), "Requests");
    await userEvent.click(screen.getByRole("button", { name: "Create application" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Application created.");
    expect(screen.getByRole("link", { name: "Requests" })).toBeVisible();
  });
});
