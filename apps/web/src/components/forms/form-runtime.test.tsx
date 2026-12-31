import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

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
});
