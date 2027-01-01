import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { IdentityApiError } from "@/lib/identity-api";

import { FormRuntime } from "./form-runtime";

const titleId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1";
const notesId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2";
const layout = [
  {
    id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1",
    kind: "section" as const,
    label: "Request",
    children: [
      {
        id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2",
        kind: "field" as const,
        fieldId: titleId,
        span: 12,
      },
      {
        id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb3",
        kind: "field" as const,
        fieldId: notesId,
        span: 12,
      },
    ],
  },
];
const fields = [
  {
    id: titleId,
    label: "Title",
    fieldType: "text",
    required: true,
    readOnly: false,
    access: "write" as const,
  },
  {
    id: notesId,
    label: "Notes",
    fieldType: "text",
    required: false,
    readOnly: true,
    access: "read" as const,
  },
];

describe("FormRuntime", () => {
  it("applies create defaults, keeps read-only fields locked and omits hidden fields", async () => {
    const onSubmit = vi.fn();
    render(
      <FormRuntime
        mode="create"
        layout={layout}
        fields={fields}
        values={{ [titleId]: "Draft title" }}
        submitLabel="Check mode preview"
        onSubmit={onSubmit}
      />,
    );
    expect(screen.getByDisplayValue("Draft title")).toBeVisible();
    expect(screen.getByLabelText("Notes")).toBeDisabled();
    expect(screen.queryByLabelText("Salary")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Check mode preview" }));
    expect(onSubmit).toHaveBeenCalledWith({
      [titleId]: "Draft title",
      [notesId]: "",
    });
  });

  it("shows, requires and locks fields from current values", async () => {
    const onSubmit = vi.fn();
    const ruledFields = [
      {
        ...fields[0],
        required: false,
        validation: [
          {
            kind: "readOnlyWhen",
            condition: {
              formatVersion: 1,
              expression: {
                op: "eq",
                left: { fieldId: titleId },
                right: { type: "text", value: "Lock title" },
              },
            },
          },
        ],
      },
      {
        ...fields[1],
        readOnly: false,
        access: "write" as const,
        validation: [
          {
            kind: "visibleWhen",
            condition: {
              formatVersion: 1,
              expression: {
                op: "eq",
                left: { fieldId: titleId },
                right: { type: "text", value: "Show notes" },
              },
            },
          },
          {
            kind: "requiredWhen",
            condition: {
              formatVersion: 1,
              expression: {
                op: "eq",
                left: { fieldId: titleId },
                right: { type: "text", value: "Show notes" },
              },
            },
          },
        ],
      },
    ];
    render(
      <FormRuntime
        mode="create"
        layout={layout}
        fields={ruledFields}
        values={{ [titleId]: "Draft title" }}
        submitLabel="Check mode preview"
        onSubmit={onSubmit}
      />,
    );
    expect(screen.queryByLabelText(/Notes/)).not.toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText("Title"));
    await userEvent.type(screen.getByLabelText("Title"), "Show notes");
    expect(await screen.findByLabelText(/Notes/)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Check mode preview" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This field is required.");
    expect(onSubmit).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText(/Notes/), "Ready");
    expect(screen.getByLabelText(/Notes/)).toHaveValue("Ready");
    await userEvent.click(screen.getByRole("button", { name: "Check mode preview" }));
    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        [titleId]: "Show notes",
        [notesId]: "Ready",
      });
    });
  });

  it("ignores a second submit while the first is in flight", async () => {
    let release: (() => void) | undefined;
    const onSubmit = vi.fn(
      () =>
        new Promise<void>((resolve) => {
          release = resolve;
        }),
    );
    render(
      <FormRuntime
        mode="create"
        layout={layout}
        fields={fields}
        values={{ [titleId]: "Draft title" }}
        submitLabel="Check mode preview"
        onSubmit={onSubmit}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Check mode preview" }));
    expect(await screen.findByRole("button", { name: "Submitting…" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Submitting…" }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
    release?.();
  });

  it("blocks retry after a stale record version until reload", async () => {
    const onSubmit = vi.fn(async () => {
      throw new IdentityApiError(409, {
        error: {
          code: "RECORD_VERSION_CONFLICT",
          message: "The record version is stale.",
          requestId: "web",
        },
      });
    });
    const onReload = vi.fn();
    render(
      <FormRuntime
        mode="edit"
        layout={layout}
        fields={fields}
        values={{ [titleId]: "Paper" }}
        submitLabel="Save record"
        onSubmit={onSubmit}
        onReload={onReload}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Save record" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This record changed. Reload and try again.",
    );
    expect(screen.getByRole("button", { name: "Save record" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Reload record" }));
    expect(onReload).toHaveBeenCalledTimes(1);
  });

  it("renders view mode without a submit control", () => {
    render(
      <FormRuntime
        mode="view"
        layout={layout}
        fields={fields}
        values={{ [titleId]: "Paper", [notesId]: "Internal" }}
        submitLabel="Check mode preview"
      />,
    );
    expect(screen.getByDisplayValue("Paper")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Check mode preview" })).not.toBeInTheDocument();
  });

  it("moves focus through labeled fields and submits from the keyboard", async () => {
    const onSubmit = vi.fn();
    render(
      <FormRuntime
        mode="create"
        layout={layout}
        fields={fields}
        values={{ [titleId]: "Paper" }}
        submitLabel="Check mode preview"
        onSubmit={onSubmit}
      />,
    );
    const title = screen.getByLabelText(/Title/);
    title.focus();
    expect(title).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole("button", { name: "Check mode preview" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        [titleId]: "Paper",
        [notesId]: "",
      });
    });
  });

  it("shows required and backend field errors on the matching control", async () => {
    const onSubmit = vi.fn(async () => {
      throw new IdentityApiError(400, {
        error: {
          code: "VALIDATION_FAILED",
          message: "Please correct the highlighted fields.",
          requestId: "web",
          fields: [{ fieldId: titleId, message: "Enter a title." }],
        },
      });
    });
    render(
      <FormRuntime
        mode="create"
        layout={layout}
        fields={fields}
        submitLabel="Check mode preview"
        onSubmit={onSubmit}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Check mode preview" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This field is required.");
    expect(onSubmit).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText(/Title/), "Paper");
    await userEvent.click(screen.getByRole("button", { name: "Check mode preview" }));
    expect(await screen.findByText("Enter a title.")).toBeVisible();
    expect(screen.getByText("Please correct the highlighted fields.")).toBeVisible();
    expect(screen.getByLabelText(/Title/)).toHaveAttribute("aria-invalid", "true");
  });

  it("stacks runtime columns on a narrow viewport", () => {
    render(
      <FormRuntime
        mode="create"
        layout={[
          {
            id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1",
            kind: "section",
            label: "Request",
            children: [
              {
                id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb4",
                kind: "columns",
                count: 2,
                children: [
                  {
                    id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2",
                    kind: "field",
                    fieldId: titleId,
                    span: 6,
                  },
                  {
                    id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb3",
                    kind: "field",
                    fieldId: notesId,
                    span: 6,
                  },
                ],
              },
            ],
          },
        ]}
        fields={[
          { ...fields[0], required: false },
          { ...fields[1], readOnly: false, access: "write" },
        ]}
        values={{ [titleId]: "Paper", [notesId]: "Ready" }}
        submitLabel="Check mode preview"
        onSubmit={vi.fn()}
      />,
    );
    const columns = document.querySelector("[data-layout-kind='columns']");
    expect(columns).toHaveClass("grid-cols-1");
    expect(columns).toHaveClass("md:grid-cols-2");
    expect(screen.getByLabelText("Title")).toBeVisible();
    expect(screen.getByLabelText("Notes")).toBeVisible();
  });
});
