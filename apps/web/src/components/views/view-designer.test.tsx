import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ViewDesigner } from "./view-designer";

const field = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  organizationId: "org-1",
  entityId: "33333333-3333-4333-8333-333333333333",
  alias: "title",
  label: "Title",
  description: "",
  fieldType: "text",
  required: false,
  unique: false,
  readOnly: false,
  searchable: false,
  indexed: false,
  defaultValue: null,
  validation: [],
  configuration: { minLength: 0, maxLength: 200, trim: true },
  status: "active",
  sortOrder: 0,
  options: [],
};

const emptyView = {
  id: "66666666-6666-4666-8666-666666666666",
  organizationId: "org-1",
  applicationId: "app-1",
  entityId: "33333333-3333-4333-8333-333333333333",
  name: "Open requests",
  alias: "open-requests",
  status: "active",
  draftRevision: 1,
  draftDefinition: {
    formatVersion: 1,
    viewId: "66666666-6666-4666-8666-666666666666",
    entityId: "33333333-3333-4333-8333-333333333333",
    name: "Open requests",
    kind: "grid",
    columns: [{ fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1", label: "Title" }],
    sort: [],
    filter: null,
    actions: ["create", "edit", "view"],
    forms: { create: null, edit: null, view: null },
  },
  activeVersionId: null,
};

describe("ViewDesigner", () => {
  it("creates a view, saves column labels and shows a synthetic preview", async () => {
    let views = [] as (typeof emptyView)[];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/views") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: views.length ? 4 : 3,
            entityDraftRevision: 2,
            views,
            forms: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/views") && init?.method === "POST") {
        views = [emptyView];
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 4,
            entityDraftRevision: 3,
            view: emptyView,
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/preview") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            applicationDraftRevision: 4,
            viewId: emptyView.id,
            viewDraftRevision: 1,
            entityId: emptyView.entityId,
            source: "draft",
            liveRecords: false,
            definition: emptyView.draftDefinition,
            fields: [
              {
                id: field.id,
                label: "Title",
                fieldType: "text",
                configuration: field.configuration,
                options: [],
              },
            ],
            rows: [
              {
                id: "00000000-0000-4000-8000-000000000001",
                data: { [field.id]: "Sample text" },
              },
            ],
            lookups: {},
            requestId: "web",
          }),
        };
      }
      if (url.includes(`/views/${emptyView.id}`) && init?.method === "PATCH") {
        const body = JSON.parse(String(init.body)) as {
          definition: typeof emptyView.draftDefinition;
        };
        views = [
          {
            ...emptyView,
            name: body.definition.name,
            draftRevision: 2,
            draftDefinition: body.definition,
          },
        ];
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: emptyView.entityId,
            draftRevision: 5,
            entityDraftRevision: 4,
            view: views[0],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(
      <ViewDesigner
        organizationId="org-1"
        applicationId="app-1"
        entityId="33333333-3333-4333-8333-333333333333"
        fields={[field]}
        draftRevision={3}
        onDraftRevision={() => undefined}
      />,
    );

    expect(await screen.findByText("No views yet.")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Create view" }));
    expect(await screen.findByRole("heading", { name: "Synthetic preview" })).toBeVisible();
    expect(screen.getByText("Sample text")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open" })).toBeNull();
    await userEvent.clear(screen.getByLabelText("Title label"));
    await userEvent.type(screen.getByLabelText("Title label"), "Request title");
    await userEvent.click(screen.getByRole("button", { name: "Save view" }));
    expect(await screen.findByRole("status")).toHaveTextContent("View saved.");
    const saveCall = fetchImpl.mock.calls.find(
      ([input, init]) =>
        String(input).includes(`/views/${emptyView.id}`) && init?.method === "PATCH",
    );
    expect(saveCall).toBeDefined();
    expect(JSON.parse(String(saveCall?.[1]?.body)).definition.columns[0].label).toBe(
      "Request title",
    );
  });

  it("saves the draft view from the keyboard and keeps the preview synthetic", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/views") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 4,
            entityDraftRevision: 2,
            views: [emptyView],
            forms: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/preview") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            applicationDraftRevision: 4,
            viewId: emptyView.id,
            viewDraftRevision: 1,
            entityId: emptyView.entityId,
            source: "draft",
            liveRecords: false,
            definition: emptyView.draftDefinition,
            fields: [
              {
                id: field.id,
                label: "Title",
                fieldType: "text",
                configuration: field.configuration,
                options: [],
              },
            ],
            rows: [
              {
                id: "00000000-0000-4000-8000-000000000001",
                data: { [field.id]: "Sample text" },
              },
            ],
            lookups: {},
            requestId: "web",
          }),
        };
      }
      if (url.includes(`/views/${emptyView.id}`) && init?.method === "PATCH") {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: emptyView.entityId,
            draftRevision: 5,
            entityDraftRevision: 4,
            view: { ...emptyView, draftRevision: 2 },
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);
    const user = userEvent.setup();
    render(
      <ViewDesigner
        organizationId="org-1"
        applicationId="app-1"
        entityId="33333333-3333-4333-8333-333333333333"
        fields={[field]}
        draftRevision={4}
        onDraftRevision={() => undefined}
      />,
    );
    expect(await screen.findByText("Sample text")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Open" })).toBeNull();
    screen.getByRole("button", { name: "Save view" }).focus();
    await user.keyboard("{Enter}");
    expect(await screen.findByRole("status")).toHaveTextContent("View saved.");
  });
});
