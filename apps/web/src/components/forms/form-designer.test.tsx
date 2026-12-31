import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { FormDesigner } from "./form-designer";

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

const emptyForm = {
  id: "55555555-5555-4555-8555-555555555555",
  organizationId: "org-1",
  applicationId: "app-1",
  entityId: "33333333-3333-4333-8333-333333333333",
  name: "Request form",
  alias: "request-form",
  status: "active",
  draftRevision: 1,
  draftDefinition: {
    formatVersion: 1,
    formId: "55555555-5555-4555-8555-555555555555",
    entityId: "33333333-3333-4333-8333-333333333333",
    name: "Request form",
    modes: ["create", "edit", "view"],
    layout: [],
  },
  activeVersionId: null,
};

describe("FormDesigner", () => {
  it("creates a form and saves inserted layout nodes", async () => {
    let forms = [] as (typeof emptyForm)[];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      if (url.endsWith("/forms") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 3,
            entityDraftRevision: 2,
            forms,
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/forms") && init?.method === "POST") {
        forms = [emptyForm];
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 4,
            entityDraftRevision: 3,
            form: emptyForm,
            requestId: "web",
          }),
        };
      }
      if (url.includes(`/forms/${emptyForm.id}/runtime`) && (!init || init.method === undefined)) {
        const mode = new URL(url, "http://127.0.0.1").searchParams.get("mode") ?? "create";
        const placed = forms[0]?.draftDefinition.layout.length
          ? [
              {
                id: field.id,
                label: field.label,
                fieldType: field.fieldType,
                required: false,
                readOnly: mode === "view",
                access: mode === "view" ? "read" : "write",
                options: [],
              },
            ]
          : [];
        return {
          ok: true,
          json: async () => ({
            formId: emptyForm.id,
            entityId: emptyForm.entityId,
            applicationId: "app-1",
            formVersionId: null,
            schemaVersionId: null,
            source: "draft",
            mode,
            modes: ["create", "edit", "view"],
            name: "Request form",
            layout: forms[0]?.draftDefinition.layout ?? [],
            fields: placed,
            values: placed.length ? { [field.id]: "Draft title" } : {},
            recordId: null,
            recordVersion: null,
            requestId: "web",
          }),
        };
      }
      if (url.endsWith(`/forms/${emptyForm.id}`) && init?.method === "PATCH") {
        const body = JSON.parse(String(init.body)) as {
          definition: typeof emptyForm.draftDefinition;
        };
        forms = [
          {
            ...emptyForm,
            draftRevision: 2,
            draftDefinition: body.definition,
          },
        ];
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 5,
            entityDraftRevision: 4,
            form: forms[0],
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);
    const onDraftRevision = vi.fn();

    render(
      <FormDesigner
        organizationId="org-1"
        applicationId="app-1"
        entityId="33333333-3333-4333-8333-333333333333"
        fields={[field]}
        draftRevision={3}
        onDraftRevision={onDraftRevision}
      />,
    );
    expect(await screen.findByText("No forms yet.")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Create form" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Form created.");
    await userEvent.click(screen.getByRole("button", { name: "Add section" }));
    await userEvent.click(screen.getByRole("button", { name: /^Section/ }));
    await userEvent.selectOptions(screen.getByLabelText("Unused field"), field.id);
    await userEvent.click(screen.getByRole("button", { name: "Insert field" }));
    await userEvent.click(screen.getByRole("button", { name: "Save form layout" }));
    expect(await screen.findByText("Form layout saved.")).toBeVisible();
    expect(screen.getAllByRole("heading", { name: "Section" }).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText("Title")[0]).toBeDisabled();
    expect(await screen.findByDisplayValue("Draft title")).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("Form mode"), "view");
    expect(await screen.findByDisplayValue("Draft title")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Check mode preview" })).not.toBeInTheDocument();
  });
});
