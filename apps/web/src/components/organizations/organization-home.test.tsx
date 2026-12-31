import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { OrganizationHome } from "./organization-home";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

describe("OrganizationHome", () => {
  it("shows a create error from the API", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/organizations") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({ organizations: [], requestId: "web" }),
        };
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return {
          ok: true,
          json: async () => ({ csrfToken: "csrf", requestId: "web" }),
        };
      }
      return {
        ok: false,
        status: 409,
        json: async () => ({
          error: {
            code: "UNIQUE_CONFLICT",
            message: "An organization with this slug already exists.",
            requestId: "web",
          },
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<OrganizationHome />);
    expect(await screen.findByText("No organizations yet. Create one to continue.")).toBeVisible();
    await userEvent.type(screen.getByLabelText("Name"), "Acme Tools");
    await userEvent.type(screen.getByLabelText("Slug"), "acme-tools");
    await userEvent.click(screen.getByRole("button", { name: "Create organization" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An organization with this slug already exists.",
    );
  });
});
