import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { EntityEditor } from "./entity-editor";

const field = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  organizationId: "org-1",
  entityId: "entity-1",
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

describe("EntityEditor", () => {
  it("distinguishes storage fields from form layout and reorders fields", async () => {
    let listed = [
      field,
      {
        ...field,
        id: "33333333-3333-4333-8333-333333333333",
        alias: "amount",
        label: "Amount",
        fieldType: "currency",
        configuration: { currency: "INR", precision: 18, scale: 2, minValue: "0.00" },
        sortOrder: 1,
      },
    ];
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
      if (url.endsWith("/entities/entity-1") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            draftRevision: 3,
            entity: {
              id: "entity-1",
              organizationId: "org-1",
              applicationId: "app-1",
              name: "Purchase request",
              alias: "purchase-request",
              status: "active",
              draftRevision: 1,
              activeVersionId: null,
            },
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/entities") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            draftRevision: 3,
            entities: [
              {
                id: "entity-1",
                organizationId: "org-1",
                applicationId: "app-1",
                name: "Purchase request",
                alias: "purchase-request",
                status: "active",
                draftRevision: 1,
                activeVersionId: null,
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/fields") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 3,
            entityDraftRevision: 2,
            fields: listed,
            archivedFields: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/forms") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 3,
            entityDraftRevision: 2,
            forms: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/form-selection") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 3,
            entityDraftRevision: 2,
            selection: {
              formatVersion: 1,
              actions: { create: null, edit: null, view: null },
              views: [],
            },
            requestId: "web",
          }),
        };
      }
      if (url.includes("/dependencies") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
            referenced: true,
            canArchive: true,
            rules: [],
            permissions: [{ id: "perm-1", roleKey: "employee", access: "write" }],
            lookupLinks: [],
            savedFilters: [],
            forms: [],
            views: [],
            workflows: [],
            templates: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/fields/reorder") && init?.method === "POST") {
        listed = [listed[1], listed[0]];
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 4,
            entityDraftRevision: 3,
            fields: listed,
            archivedFields: [],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<EntityEditor organizationId="org-1" applicationId="app-1" entityId="entity-1" />);
    expect(
      await screen.findByText(
        "This list is the entity storage schema and field order. It is not a form layout.",
      ),
    ).toBeVisible();
    expect(screen.getByRole("heading", { name: "Stored fields" })).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Move Title down" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Field order updated.");
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Amount");
    expect(items[1]).toHaveTextContent("Title");
  });

  it("opens the reusable condition editor for field rules", async () => {
    const listed = [
      field,
      {
        ...field,
        id: "33333333-3333-4333-8333-333333333333",
        alias: "amount",
        label: "Amount",
        fieldType: "currency",
        configuration: { currency: "INR", precision: 18, scale: 2, minValue: "0.00" },
        sortOrder: 1,
      },
    ];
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
      if (url.endsWith("/entities/entity-1") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            draftRevision: 3,
            entity: {
              id: "entity-1",
              organizationId: "org-1",
              applicationId: "app-1",
              name: "Purchase request",
              alias: "purchase-request",
              status: "active",
              draftRevision: 1,
              activeVersionId: null,
            },
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/entities") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            draftRevision: 3,
            entities: [
              {
                id: "entity-1",
                organizationId: "org-1",
                applicationId: "app-1",
                name: "Purchase request",
                alias: "purchase-request",
                status: "active",
                draftRevision: 1,
                activeVersionId: null,
              },
            ],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/fields") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 3,
            entityDraftRevision: 2,
            fields: listed,
            archivedFields: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/forms") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 3,
            entityDraftRevision: 2,
            forms: [],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/form-selection") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            draftRevision: 3,
            entityDraftRevision: 2,
            selection: {
              formatVersion: 1,
              actions: { create: null, edit: null, view: null },
              views: [],
            },
            requestId: "web",
          }),
        };
      }
      if (url.includes("/dependencies") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "entity-1",
            fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
            referenced: true,
            canArchive: false,
            rules: [
              {
                fieldId: "33333333-3333-4333-8333-333333333333",
                entityId: "entity-1",
                alias: "amount",
              },
            ],
            permissions: [{ id: "perm-1", roleKey: "employee", access: "write" }],
            lookupLinks: [],
            savedFilters: [],
            forms: [],
            views: [],
            workflows: [],
            templates: [],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<EntityEditor organizationId="org-1" applicationId="app-1" entityId="entity-1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Title" }));
    expect(await screen.findByRole("heading", { name: "Field rules" })).toBeVisible();
    expect(
      await screen.findByText(
        "Archive is blocked while other configuration still references this field.",
      ),
    ).toBeVisible();
    expect(screen.getByRole("button", { name: "Archive Title" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Add field rule" }));
    expect(screen.getByLabelText("Clause 1 field")).toBeVisible();
  });
});
