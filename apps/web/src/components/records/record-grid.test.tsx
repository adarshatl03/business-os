import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { RecordGrid } from "./record-grid";

describe("RecordGrid", () => {
  it("renders authorized columns and record links", () => {
    render(
      <RecordGrid
        columns={[{ fieldId: "title", label: "Title" }]}
        rows={[{ id: "rec-1", data: { title: "Paper" } }]}
        recordHref={(recordId) => `/records/${recordId}`}
      />,
    );
    expect(screen.getByRole("link", { name: "Open" })).toHaveAttribute("href", "/records/rec-1");
    expect(screen.getByText("Paper")).toBeVisible();
  });

  it("exposes sortable column headers", async () => {
    const onSort = vi.fn();
    const user = userEvent.setup();
    render(
      <RecordGrid
        columns={[{ fieldId: "title", label: "Title", sortable: true }]}
        rows={[{ id: "rec-1", data: { title: "Paper" } }]}
        recordHref={(recordId) => `/records/${recordId}`}
        sortFieldId="title"
        sortDirection="asc"
        onSort={onSort}
      />,
    );
    expect(screen.getByRole("columnheader", { name: "Title ↑" })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );
    await user.click(screen.getByRole("button", { name: "Title ↑" }));
    expect(onSort).toHaveBeenCalledWith("title");
  });

  it("formats typed values and authorized lookup labels", () => {
    render(
      <RecordGrid
        columns={[
          {
            fieldId: "amount",
            label: "Amount",
            field: { fieldType: "currency", configuration: { currency: "INR" } },
          },
          {
            fieldId: "status",
            label: "Status",
            field: {
              fieldType: "dropdown",
              options: [{ id: "opt-1", label: "Ready" }],
            },
          },
          { fieldId: "vendor", label: "Vendor", field: { fieldType: "lookup" } },
          { fieldId: "blocked", label: "Blocked", field: { fieldType: "lookup" } },
        ]}
        rows={[
          {
            id: "rec-1",
            data: {
              amount: "12.50",
              status: "opt-1",
              vendor: "vendor-1",
              blocked: "vendor-2",
            },
            lookups: {
              vendor: { id: "vendor-1", label: "Acme Paper", missing: false },
              blocked: { id: "vendor-2", label: null, missing: true },
            },
          },
        ]}
        recordHref={(recordId) => `/records/${recordId}`}
      />,
    );
    expect(screen.getByText("12.50 INR")).toBeVisible();
    expect(screen.getByText("Ready")).toBeVisible();
    expect(screen.getByText("Acme Paper")).toBeVisible();
    expect(screen.getByText("Unavailable lookup")).toBeVisible();
    expect(screen.queryByText("vendor-2")).toBeNull();
  });

  it("exposes permitted edit, delete and selection controls", async () => {
    const onToggleSelect = vi.fn();
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <RecordGrid
        columns={[{ fieldId: "title", label: "Title" }]}
        rows={[{ id: "rec-1", recordVersion: 1, data: { title: "Paper" } }]}
        recordHref={(recordId) => `/records/${recordId}`}
        editHref={(recordId) => `/records/${recordId}/edit`}
        selectedIds={[]}
        onToggleSelect={onToggleSelect}
        onDelete={onDelete}
      />,
    );
    expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute(
      "href",
      "/records/rec-1/edit",
    );
    await user.click(screen.getByLabelText("Select record rec-1"));
    expect(onToggleSelect).toHaveBeenCalledWith("rec-1");
    await user.click(screen.getByRole("button", { name: "Delete" }));
    expect(onDelete).toHaveBeenCalledWith("rec-1");
  });

  it("keeps the grid in a horizontally scrollable region", () => {
    const { container } = render(
      <RecordGrid
        columns={[{ fieldId: "title", label: "Title" }]}
        rows={[{ id: "rec-1", data: { title: "Paper" } }]}
        recordHref={(recordId) => `/records/${recordId}`}
      />,
    );
    expect(container.querySelector(".overflow-x-auto")).not.toBeNull();
  });

  it("sorts a column and selects a row from the keyboard", async () => {
    const onSort = vi.fn();
    const onToggleSelect = vi.fn();
    const user = userEvent.setup();
    render(
      <RecordGrid
        columns={[{ fieldId: "title", label: "Title", sortable: true }]}
        rows={[{ id: "rec-1", data: { title: "Paper" } }]}
        recordHref={(recordId) => `/records/${recordId}`}
        onSort={onSort}
        selectedIds={[]}
        onToggleSelect={onToggleSelect}
      />,
    );
    screen.getByRole("button", { name: "Title" }).focus();
    await user.keyboard("{Enter}");
    expect(onSort).toHaveBeenCalledWith("title");
    screen.getByLabelText("Select record rec-1").focus();
    await user.keyboard(" ");
    expect(onToggleSelect).toHaveBeenCalledWith("rec-1");
    expect(screen.getByRole("link", { name: "Open" })).toHaveAttribute("href", "/records/rec-1");
  });
});
