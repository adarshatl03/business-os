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
    let selection = {
      formatVersion: 1 as const,
      actions: {
        create: null as string | null,
        edit: null as string | null,
        view: null as string | null,
      },
      views: [] as Array<{ viewId: string; formId: string }>,
    };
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
      if (url.endsWith("/form-selection") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 3,
            entityDraftRevision: 2,
            selection,
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/form-selection") && init?.method === "PATCH") {
        const body = JSON.parse(String(init.body)) as { selection: typeof selection };
        selection = body.selection;
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 6,
            entityDraftRevision: 5,
            selection,
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/forms") && init?.method === "POST") {
        forms = [emptyForm];
        selection = {
          formatVersion: 1,
          actions: { create: emptyForm.id, edit: emptyForm.id, view: emptyForm.id },
          views: [],
        };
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
      if (
        (url.includes(`/forms/${emptyForm.id}/runtime`) || url.includes("/forms/runtime")) &&
        (!init || init.method === undefined)
      ) {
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
            name: body.definition.name,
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
    await userEvent.clear(screen.getByLabelText("Section label"));
    await userEvent.type(screen.getByLabelText("Section label"), "Request");
    await userEvent.selectOptions(screen.getByLabelText("Unused field"), field.id);
    await userEvent.click(screen.getByRole("button", { name: "Insert field" }));
    await userEvent.click(screen.getByRole("button", { name: /^Title/ }));
    await userEvent.selectOptions(screen.getByLabelText("Span for Title"), "6");
    await userEvent.click(screen.getByRole("button", { name: "Edit form properties" }));
    await userEvent.clear(screen.getByLabelText("Form name"));
    await userEvent.type(screen.getByLabelText("Form name"), "Intake form");
    await userEvent.click(screen.getByLabelText("Allow view"));
    await userEvent.click(screen.getByRole("button", { name: "Save form layout" }));
    expect(await screen.findByText("Form layout saved.")).toBeVisible();
    expect(screen.getAllByRole("heading", { name: "Request" }).length).toBeGreaterThan(0);
    expect(screen.getAllByLabelText("Title")[0]).toBeDisabled();
    expect(await screen.findByDisplayValue("Sample text")).toBeVisible();
    expect(await screen.findByDisplayValue("Draft title")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Check synthetic preview" }));
    expect(
      await screen.findByText("Synthetic preview is valid. Live records were not changed."),
    ).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("Form for create"), emptyForm.id);
    await userEvent.click(screen.getByRole("button", { name: "Save form selection" }));
    expect(await screen.findByText("Form selection saved.")).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("Form mode"), "view");
    expect(await screen.findByDisplayValue("Draft title")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Check mode preview" })).not.toBeInTheDocument();
  });

  it("keeps unsaved layout edits when a form switch is cancelled", async () => {
    const approvalForm = {
      ...emptyForm,
      id: "66666666-6666-4666-8666-666666666666",
      name: "Approval form",
      alias: "approval-form",
      draftDefinition: {
        ...emptyForm.draftDefinition,
        formId: "66666666-6666-4666-8666-666666666666",
        name: "Approval form",
        layout: [],
      },
    };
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
            forms: [emptyForm, approvalForm],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/form-selection") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 3,
            entityDraftRevision: 2,
            selection: {
              formatVersion: 1,
              actions: { create: emptyForm.id, edit: emptyForm.id, view: emptyForm.id },
              views: [],
            },
            requestId: "web",
          }),
        };
      }
      if (url.includes("/runtime") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            formId: emptyForm.id,
            entityId: emptyForm.entityId,
            applicationId: "app-1",
            formVersionId: null,
            schemaVersionId: null,
            source: "draft",
            mode: "create",
            modes: ["create", "edit", "view"],
            name: "Request form",
            layout: [],
            fields: [],
            values: {},
            recordId: null,
            recordVersion: null,
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);

    render(
      <FormDesigner
        organizationId="org-1"
        applicationId="app-1"
        entityId="33333333-3333-4333-8333-333333333333"
        fields={[field]}
        draftRevision={3}
        onDraftRevision={vi.fn()}
      />,
    );
    expect(await screen.findByLabelText("Selected form")).toHaveValue(emptyForm.id);
    await userEvent.click(screen.getByRole("button", { name: "Add section" }));
    expect(await screen.findByText("You have unsaved form changes.")).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText("Selected form"), approvalForm.id);
    expect(confirm).toHaveBeenCalledWith("Discard unsaved form changes?");
    expect(screen.getByLabelText("Selected form")).toHaveValue(emptyForm.id);
    expect(screen.getByRole("button", { name: /^Section/ })).toBeVisible();
    confirm.mockReturnValue(true);
    await userEvent.selectOptions(screen.getByLabelText("Selected form"), approvalForm.id);
    expect(screen.getByLabelText("Selected form")).toHaveValue(approvalForm.id);
    expect(screen.queryByText("You have unsaved form changes.")).not.toBeInTheDocument();
    confirm.mockRestore();
  });

  it("saves the layout from the keyboard and shows a designer error", async () => {
    const savedForm = {
      ...emptyForm,
      draftDefinition: {
        ...emptyForm.draftDefinition,
        layout: [
          {
            id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
            kind: "section" as const,
            label: "Request",
            children: [
              {
                id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2",
                kind: "columns" as const,
                count: 2,
                children: [
                  {
                    id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
                    kind: "field" as const,
                    fieldId: field.id,
                    span: 6,
                  },
                ],
              },
            ],
          },
        ],
      },
    };
    let failSave = false;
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
            forms: [savedForm],
            requestId: "web",
          }),
        };
      }
      if (url.endsWith("/form-selection") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 3,
            entityDraftRevision: 2,
            selection: {
              formatVersion: 1,
              actions: { create: savedForm.id, edit: savedForm.id, view: savedForm.id },
              views: [],
            },
            requestId: "web",
          }),
        };
      }
      if (url.includes("/runtime") && (!init || init.method === undefined)) {
        return {
          ok: true,
          json: async () => ({
            formId: savedForm.id,
            entityId: savedForm.entityId,
            applicationId: "app-1",
            formVersionId: null,
            schemaVersionId: null,
            source: "draft",
            mode: "create",
            modes: ["create", "edit", "view"],
            name: "Request form",
            layout: savedForm.draftDefinition.layout,
            fields: [
              {
                id: field.id,
                label: "Title",
                fieldType: "text",
                required: false,
                readOnly: false,
                access: "write",
              },
            ],
            values: { [field.id]: "Draft title" },
            recordId: null,
            recordVersion: null,
            requestId: "web",
          }),
        };
      }
      if (init?.method === "PATCH" && url.includes(`/forms/${savedForm.id}`)) {
        if (failSave) {
          return {
            ok: false,
            status: 400,
            json: async () => ({
              error: {
                code: "VALIDATION_FAILED",
                message: "Enter a supported layout node kind.",
                requestId: "web",
              },
            }),
          };
        }
        return {
          ok: true,
          json: async () => ({
            applicationId: "app-1",
            entityId: "33333333-3333-4333-8333-333333333333",
            draftRevision: 4,
            entityDraftRevision: 3,
            form: { ...savedForm, draftRevision: 2 },
            requestId: "web",
          }),
        };
      }
      return { ok: false, status: 500, json: async () => null };
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(
      <FormDesigner
        organizationId="org-1"
        applicationId="app-1"
        entityId="33333333-3333-4333-8333-333333333333"
        fields={[field]}
        draftRevision={3}
        onDraftRevision={vi.fn()}
      />,
    );
    expect(await screen.findByRole("button", { name: /^Request/ })).toBeVisible();
    const columns = document.querySelector("[data-layout-kind='columns']");
    expect(columns).toHaveClass("grid-cols-1");
    expect(columns).toHaveClass("md:grid-cols-2");
    const save = screen.getByRole("button", { name: "Save form layout" });
    save.focus();
    expect(save).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByText("Form layout saved.")).toBeVisible();
    failSave = true;
    await userEvent.click(screen.getByRole("button", { name: "Add section" }));
    await userEvent.click(screen.getByRole("button", { name: "Save form layout" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Enter a supported layout node kind.",
    );
  });
});
