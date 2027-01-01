import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { RecordListScreen } from "./record-screens";

const nav = vi.hoisted(() => ({
  search: "",
  pathname: "/organizations/org-1/apps/app-1/entities/ent-1",
  replace: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: nav.replace }),
  usePathname: () => nav.pathname,
  useSearchParams: () => new URLSearchParams(nav.search),
}));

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

const schema = {
  entityId: "ent-1",
  schemaVersionId: "schema-1",
  current: true,
  formatVersion: 1,
  fields: [{ id: "title", label: "Title", fieldType: "text" }],
};

function queryResult(overrides: Record<string, unknown> = {}) {
  return {
    items: [],
    total: 0,
    pageSize: 50,
    hasMore: false,
    nextCursor: null,
    requestId: "web",
    ...overrides,
  };
}

describe("RecordListScreen", () => {
  it("shows an empty authorized record list", async () => {
    nav.search = "";
    nav.replace.mockReset();
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return { ok: true, json: async () => queryResult() };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("No records are available.")).toBeVisible();
    expect(screen.getByRole("link", { name: "Create record" })).toHaveAttribute(
      "href",
      "/organizations/org-1/apps/app-1/entities/ent-1/records/new",
    );
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });

  it("sends search, page size and cursor from the URL to the authorized query", async () => {
    nav.search = "q=paper&pageSize=25&cursor=page-2";
    nav.replace.mockReset();
    const fetchMock = vi.fn();
    stubFetch((url, init) => {
      fetchMock(url, init);
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper" },
                },
              ],
              total: 26,
              pageSize: 25,
              hasMore: false,
            }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("Paper")).toBeVisible();
    const queryCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).endsWith("/records/query"),
    );
    expect(JSON.parse(String(queryCall?.[1]?.body))).toMatchObject({
      search: "paper",
      pageSize: 25,
      cursor: "page-2",
      relationshipDepth: 1,
    });
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
  });

  it("writes search, filter and reset state into the URL", async () => {
    nav.search = "";
    nav.replace.mockReset();
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return { ok: true, json: async () => queryResult() };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    await screen.findByText("No records are available.");
    await user.type(screen.getByLabelText("Search"), "reams");
    await user.selectOptions(screen.getByLabelText("Filter field"), "title");
    await user.type(screen.getByLabelText("Filter value"), "Printer");
    await user.click(screen.getByRole("button", { name: "Apply" }));
    expect(nav.replace).toHaveBeenCalledWith(
      "/organizations/org-1/apps/app-1/entities/ent-1?q=reams&filterField=title&filterValue=Printer",
    );
    await user.click(screen.getByRole("button", { name: "Reset" }));
    expect(nav.replace).toHaveBeenCalledWith("/organizations/org-1/apps/app-1/entities/ent-1");
  });

  it("writes column visibility into the URL and requests only visible fields", async () => {
    nav.search = "";
    nav.replace.mockReset();
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return {
          ok: true,
          json: async () => ({
            ...schema,
            fields: [
              { id: "title", label: "Title", fieldType: "text" },
              { id: "notes", label: "Notes", fieldType: "text" },
            ],
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper", notes: "Hidden soon" },
                },
              ],
              total: 1,
            }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("Paper")).toBeVisible();
    expect(screen.getByText("Hidden soon")).toBeVisible();
    await user.click(screen.getByLabelText("Notes"));
    await user.click(screen.getByRole("button", { name: "Apply" }));
    expect(nav.replace).toHaveBeenCalledWith(
      "/organizations/org-1/apps/app-1/entities/ent-1?columns=title",
    );
  });

  it("reports bulk delete results for selected rows", async () => {
    nav.search = "";
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
            actions: ["create", "edit", "view", "delete"],
            forms: { create: null, edit: null, view: null },
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper" },
                },
              ],
              total: 1,
            }),
        };
      }
      if (url.endsWith("/records/bulk-delete")) {
        return {
          ok: true,
          json: async () => ({
            requested: 1,
            succeeded: 1,
            failed: 0,
            results: [{ id: "rec-1", status: "deleted" }],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByText("Paper")).toBeVisible();
    await user.click(screen.getByLabelText("Select record rec-1"));
    await user.click(await screen.findByRole("button", { name: "Delete selected" }));
    expect(await screen.findByText("Deleted 1 record. 0 could not be deleted.")).toBeVisible();
  });

  it("shows a forbidden state when record access is denied", async () => {
    nav.search = "";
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
    nav.search = "";
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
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

  it("saves, applies and reports a stale saved filter", async () => {
    const savedId = "11111111-1111-4111-8111-111111111111";
    nav.search = "";
    nav.replace.mockReset();
    stubFetch((url, init) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({
            savedFilter: {
              id: savedId,
              entityId: "ent-1",
              name: "Open paper",
              formatVersion: 1,
              schemaVersionId: "schema-1",
              query: {
                filter: {
                  op: "eq",
                  left: { fieldId: "title" },
                  right: { type: "text", value: "Paper" },
                },
                search: null,
                sort: [],
                select: ["title"],
                pageSize: 50,
              },
              createdAt: "2027-01-01T00:00:00Z",
              updatedAt: "2027-01-01T00:00:00Z",
            },
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: savedId,
                entityId: "ent-1",
                name: "Open paper",
                formatVersion: 1,
                schemaVersionId: "schema-1",
                query: { filter: null, search: "Paper" },
                createdAt: "2027-01-01T00:00:00Z",
                updatedAt: "2027-01-01T00:00:00Z",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/records/query")) {
        return { ok: true, json: async () => queryResult() };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("No records are available.")).toBeVisible();
    await user.type(screen.getByLabelText("Saved filter name"), "Open paper");
    await user.click(screen.getByRole("button", { name: "Save filter" }));
    expect(nav.replace).toHaveBeenCalledWith(
      `/organizations/org-1/apps/app-1/entities/ent-1?savedFilter=${savedId}`,
    );

    nav.search = `savedFilter=${savedId}`;
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: savedId,
                entityId: "ent-1",
                name: "Open paper",
                formatVersion: 1,
                schemaVersionId: "schema-1",
                query: { search: "Paper" },
                createdAt: "2027-01-01T00:00:00Z",
                updatedAt: "2027-01-01T00:00:00Z",
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.includes(`/saved-filters/${savedId}`)) {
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
                  field: "filter",
                  fieldId: "filter",
                  code: "INVALID",
                  message: "Saved filter is incompatible with the current schema.",
                },
              ],
            },
          }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });
    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(
      await screen.findByText("Saved filter is incompatible with the current schema."),
    ).toBeVisible();
  });

  it("shows an incompatible published view after a schema change", async () => {
    nav.search = "";
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
                  field: "view",
                  fieldId: "view",
                  code: "INVALID_FORMAT",
                  message: "View is incompatible with the current schema.",
                },
              ],
            },
          }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByText("View is incompatible with the current schema.")).toBeVisible();
  });

  it("hides export actions until the server grants record.export", async () => {
    nav.search = "";
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return { ok: true, json: async () => queryResult() };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("No records are available.")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Export matching records" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Export all permitted records" })).toBeNull();
  });

  it("exports matching records through the authorized export API", async () => {
    nav.search = "q=paper";
    const fetchMock = vi.fn();
    stubFetch((url, init) => {
      fetchMock(url, init);
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
            actions: ["create", "edit", "view", "export"],
            forms: { create: null, edit: null, view: null },
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper" },
                },
              ],
              total: 1,
            }),
        };
      }
      if (url.endsWith("/records/export") && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({
            id: "exp-1",
            entityId: "ent-1",
            status: "succeeded",
            rowCount: 1,
            expiresAt: "2027-01-02T00:00:00Z",
            createdAt: "2027-01-01T00:00:00Z",
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/exports/exp-1/download")) {
        return {
          ok: true,
          blob: async () => new Blob(["recordId,title\nrec-1,Paper\n"], { type: "text/csv" }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:export"),
      revokeObjectURL: vi.fn(),
    });

    const user = userEvent.setup();
    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByText("Paper")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Delete selected" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Export matching records" }));
    expect(await screen.findByText("Exported 1 record.")).toBeVisible();
    const exportCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).endsWith("/records/export"),
    );
    expect(exportCall?.[1]).toMatchObject({ method: "POST" });
    expect(JSON.parse(String(exportCall?.[1]?.body))).toMatchObject({
      mode: "filtered",
      query: { search: "paper", select: ["title"] },
    });
  });

  it("reports a server denial when export is no longer granted", async () => {
    nav.search = "";
    stubFetch((url, init) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
            actions: ["view", "export"],
            forms: { create: null, edit: null, view: null },
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return { ok: true, json: async () => queryResult() };
      }
      if (url.endsWith("/records/export") && init?.method === "POST") {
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
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByText("No records are available.")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Export all permitted records" }));
    expect(await screen.findByText("You cannot export these records.")).toBeVisible();
  });

  it("omits hidden published columns and leaked hidden values", async () => {
    nav.search = "";
    const fetchMock = vi.fn();
    stubFetch((url, init) => {
      fetchMock(url, init);
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
            actions: ["view"],
            forms: { create: null, edit: null, view: null },
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper", salary: "hidden-pay" },
                },
              ],
              total: 1,
            }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByText("Paper")).toBeVisible();
    expect(screen.queryByText("Salary")).toBeNull();
    expect(screen.queryByText("hidden-pay")).toBeNull();
    const queryCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).endsWith("/records/query"),
    );
    expect(JSON.parse(String(queryCall?.[1]?.body)).select).toEqual(["title"]);
  });

  it("shows a no-access state when the published view is denied", async () => {
    nav.search = "";
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("You cannot view these records.");
    expect(screen.queryByText("You cannot manage this organization.")).toBeNull();
  });

  it("writes the next cursor into the URL without repeating the current page", async () => {
    nav.search = "";
    nav.replace.mockReset();
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper" },
                },
              ],
              total: 2,
              hasMore: true,
              nextCursor: "page-2",
            }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    expect(await screen.findByText("Paper")).toBeVisible();
    screen.getByRole("button", { name: "Next" }).focus();
    await user.keyboard("{Enter}");
    expect(nav.replace).toHaveBeenCalledWith(
      "/organizations/org-1/apps/app-1/entities/ent-1?cursor=page-2",
    );
  });

  it("reports partial bulk delete failures without leaking record titles", async () => {
    nav.search = "";
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return {
          ok: true,
          json: async () => ({
            ...runtimeApp,
            navigation: [{ label: "Requests", order: 10, entityId: "ent-1", viewId: "view-1" }],
          }),
        };
      }
      if (url.endsWith("/views/view-1/runtime")) {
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
            actions: ["create", "edit", "view", "delete"],
            forms: { create: null, edit: null, view: null },
          }),
        };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return {
          ok: true,
          json: async () =>
            queryResult({
              items: [
                {
                  id: "rec-1",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Paper" },
                },
                {
                  id: "rec-2",
                  recordVersion: 1,
                  schemaVersionId: "schema-1",
                  data: { title: "Peer paper" },
                },
              ],
              total: 2,
            }),
        };
      }
      if (url.endsWith("/records/bulk-delete")) {
        return {
          ok: true,
          json: async () => ({
            requested: 2,
            succeeded: 1,
            failed: 1,
            results: [
              { id: "rec-1", status: "deleted" },
              { id: "rec-2", status: "failed", code: "NOT_FOUND" },
            ],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(
      <RecordListScreen
        organizationId="org-1"
        applicationId="app-1"
        entityId="ent-1"
        viewId="view-1"
      />,
    );
    expect(await screen.findByText("Paper")).toBeVisible();
    await user.click(screen.getByLabelText("Select all records on this page"));
    await user.click(await screen.findByRole("button", { name: "Delete selected" }));
    expect(await screen.findByText("Deleted 1 record. 1 could not be deleted.")).toBeVisible();
    expect(screen.queryByText("NOT_FOUND")).toBeNull();
  });

  it("applies list filters from the keyboard", async () => {
    nav.search = "";
    nav.replace.mockReset();
    stubFetch((url) => {
      if (url.endsWith("/applications/app-1/runtime")) {
        return { ok: true, json: async () => runtimeApp };
      }
      if (url.endsWith("/entities/ent-1/schema")) {
        return { ok: true, json: async () => schema };
      }
      if (url.endsWith("/entities/ent-1/saved-filters")) {
        return { ok: true, json: async () => ({ items: [], requestId: "web" }) };
      }
      if (url.endsWith("/records/query")) {
        return { ok: true, json: async () => queryResult() };
      }
      return { ok: false, status: 500, json: async () => ({}) };
    });

    const user = userEvent.setup();
    render(<RecordListScreen organizationId="org-1" applicationId="app-1" entityId="ent-1" />);
    await screen.findByText("No records are available.");
    await user.type(screen.getByLabelText("Search"), "reams");
    screen.getByRole("button", { name: "Apply" }).focus();
    await user.keyboard("{Enter}");
    expect(nav.replace).toHaveBeenCalledWith(
      "/organizations/org-1/apps/app-1/entities/ent-1?q=reams",
    );
  });
});
