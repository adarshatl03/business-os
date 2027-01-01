import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApplicationLauncher } from "./application-launcher";

describe("ApplicationLauncher", () => {
  it("lists published applications from the runtime API", async () => {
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
      if (url.endsWith("/runtime/applications")) {
        return {
          ok: true,
          json: async () => ({
            applications: [
              {
                id: "app-1",
                slug: "requests",
                name: "Requests",
                description: "",
                icon: "",
                applicationVersionId: "ver-1",
              },
            ],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<ApplicationLauncher organizationId="org-1" />);
    expect(await screen.findByRole("link", { name: "Requests" })).toHaveAttribute(
      "href",
      "/organizations/org-1/apps/app-1",
    );
  });

  it("shows an empty published-application state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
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
        return { ok: true, json: async () => ({ applications: [], requestId: "web" }) };
      }),
    );

    render(<ApplicationLauncher organizationId="org-1" />);
    expect(await screen.findByText("No published applications are available.")).toBeVisible();
  });
});
