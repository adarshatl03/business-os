import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { RecordListScreen } from "./record-screens";

function stubFetch(handler: (url: string, init?: RequestInit) => unknown) {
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
      return handler(url, init);
    }),
  );
}

const runtimeApp = {
  applicationId: "app-1",
  applicationVersionId: "ver-1",
  slug: "requests",
  name: "Requests",
  description: "",
  icon: "",
  navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: null }],
};

describe("RecordListScreen", () => {
  it("shows an empty authorized record list", async () => {
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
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
      if (url.endsWith("/records/query")) {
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
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("No records are available.")).toBeVisible();
    expect(screen.getByRole("link", { name: "Create record" })).toHaveAttribute(
      "href",
      "/organizations/org-1/apps/app-1/entities/ent-1/records/new",
    );
  });

  it("shows a forbidden state when record access is denied", async () => {
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      return {
        ok: false,
        status: 403,
        json: async () => ({
          error: {
            code: "PERMISSION_DENIED",
            message: "You cannot manage this organization.",
            requestId: "web",
          },
        }),
      };
    });

    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("You cannot view these records.");
  });

  it("shows an error state when the query fails", async () => {
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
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
      return {
        ok: false,
        status: 500,
        json: async () => ({
          error: { code: "REQUEST_FAILED", message: "Query failed.", requestId: "web" },
        }),
      };
    });

    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Query failed.");
  });
});
