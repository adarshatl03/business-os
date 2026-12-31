import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { SignInForm } from "./identity-forms";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
}));

describe("SignInForm", () => {
  it("shows a generic authentication error", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return {
          ok: true,
          json: async () => ({ csrfToken: "csrf", requestId: "web" }),
        };
      }
      return {
        ok: false,
        status: 401,
        json: async () => ({
          error: {
            code: "AUTH_REQUIRED",
            message: "Invalid email or password.",
            requestId: "web",
          },
        }),
      };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<SignInForm />);
    await userEvent.type(screen.getByLabelText("Email"), "user@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "synthetic-pass-1");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
    vi.unstubAllGlobals();
  });
});
