import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApplicationRuntime } from "./application-runtime";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/organizations/org-1/apps/app-1/views/view-1",
  useSearchParams: () => new URLSearchParams(),
}));

function stubRuntime(payload: unknown, status = 200) {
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
      if (url.endsWith("/views/view-1/runtime") && status === 200) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            applicationVersionId: "ver-1",
            viewId: "view-1",
            viewVersionId: "view-ver-1",
            entityId: "ent-1",
            name: "Open requests",
            kind: "grid",
            columns: [{ fieldId: "title", label: "Title" }],
            sort: [],
            filter: null,
            actions: ["create", "view"],
            forms: { create: null, edit: null, view: null },
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/saved-filters") && status === 200) {
        return {
          ok: true,
          json: async () => ({ items: [], requestId: "web" }),
        };
      }
      if (url.endsWith("/entities/ent-1/schema") && status === 200) {
        return {
          ok: true,
          json: async () => ({
            entityId: "ent-1",
            schemaVersionId: "schema-1",
            current: true,
            formatVersion: 1,
            fields: [{ id: "title", label: "Title", fieldType: "text" }],
          }),
        };
      }
      if (url.endsWith("/records/query") && status === 200) {
        return {
          ok: true,
          json: async () => ({
            items: [],
            total: 0,
            pageSize: 50,
            hasMore: false,
            nextCursor: null,
            requestId: "web",
          }),
        };
      }
      return {
        ok: status === 200,
        status,
        json: async () =>
          status === 200
            ? payload
            : {
                error: {
                  code: "NOT_FOUND",
                  message: "Application not found.",
                  requestId: "web",
                },
              },
      };
    }),
  );
}

describe("ApplicationRuntime", () => {
  it("renders published navigation and ignores unpublished targets", async () => {
    stubRuntime({
      applicationId: "app-1",
      applicationVersionId: "ver-1",
      slug: "requests",
      name: "Requests",
      description: "",
      icon: "",
      navigation: [{ label: "Open requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
    });

    render(<ApplicationRuntime organizationId="org-1" applicationId="app-1" viewId="view-1" />);
    expect(await screen.findByRole("link", { name: "Open requests" })).toHaveAttribute(
      "href",
      "/organizations/org-1/apps/app-1/views/view-1",
    );
    expect(screen.getByRole("heading", { name: "Requests" })).toBeVisible();
    expect(await screen.findByText("No records are available.")).toBeVisible();
  });

  it("shows a not-found state for unpublished applications", async () => {
    stubRuntime({}, 404);
    render(<ApplicationRuntime organizationId="org-1" applicationId="app-1" />);
    expect(await screen.findByText("This application is not available.")).toBeVisible();
  });

  it("keeps published navigation without the record list on form routes", async () => {
    stubRuntime({
      applicationId: "app-1",
      applicationVersionId: "ver-1",
      slug: "requests",
      name: "Requests",
      description: "",
      icon: "",
      navigation: [{ label: "Open requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
    });

    render(
      <ApplicationRuntime
        organizationId="org-1"
        applicationId="app-1"
        viewId="view-1"
        showList={false}
      />,
    );
    expect(await screen.findByRole("link", { name: "Open requests" })).toBeVisible();
    expect(screen.queryByText("No records are available.")).toBeNull();
    expect(screen.queryByText("Loading records…")).toBeNull();
  });

  it("rejects a navigation target that is not in the published application", async () => {
    stubRuntime({
      applicationId: "app-1",
      applicationVersionId: "ver-1",
      slug: "requests",
      name: "Requests",
      description: "",
      icon: "",
      navigation: [{ label: "Open requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
    });

    render(
      <ApplicationRuntime organizationId="org-1" applicationId="app-1" viewId="view-missing" />,
    );
    expect(await screen.findByRole("link", { name: "Open requests" })).toBeVisible();
    expect(
      await screen.findByText("This navigation target is not in the published application."),
    ).toBeVisible();
    expect(screen.queryByText("No records are available.")).toBeNull();
  });
});
