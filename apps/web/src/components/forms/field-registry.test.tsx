import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { FieldControl, PILOT_FIELD_TYPES } from "./field-registry";

const options = [
  { id: "opt-1", label: "High" },
  { id: "opt-2", label: "Low" },
];

describe("FieldControl registry", () => {
  it("renders every supported pilot field type", () => {
    for (const fieldType of PILOT_FIELD_TYPES) {
      const { unmount } = render(
        <FieldControl
          field={{
            id: fieldType,
            label: `${fieldType} field`,
            fieldType,
            options,
          }}
          value={
            fieldType === "boolean"
              ? true
              : fieldType === "checkbox_group" || fieldType === "multi_select"
                ? ["opt-1"]
                : fieldType === "dropdown" || fieldType === "radio"
                  ? "opt-1"
                  : "Sample"
          }
        />,
      );
      expect(screen.getByText(`${fieldType} field`)).toBeVisible();
      unmount();
    }
  });

  it("exposes loading, error and disabled states", () => {
    const { rerender } = render(
      <FieldControl field={{ id: "title", label: "Title", fieldType: "text" }} loading />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Loading Title…");

    rerender(
      <FieldControl
        field={{ id: "title", label: "Title", fieldType: "text" }}
        value="Paper"
        error="Enter a title."
      />,
    );
    expect(screen.getByLabelText("Title")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a title.");

    rerender(
      <FieldControl
        field={{ id: "title", label: "Title", fieldType: "text" }}
        value="Paper"
        disabled
      />,
    );
    expect(screen.getByLabelText("Title")).toBeDisabled();
  });

  it("rejects an unknown field type", () => {
    render(<FieldControl field={{ id: "x", label: "Mystery", fieldType: "formula" }} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Unsupported field type.");
  });

  it("locks system fields and keeps attachment upload disabled", () => {
    const { rerender } = render(
      <FieldControl
        field={{ id: "rid", label: "Record ID", fieldType: "record_id" }}
        value="rec-1"
      />,
    );
    expect(screen.getByLabelText("Record ID")).toBeDisabled();

    rerender(
      <FieldControl field={{ id: "file", label: "Quote", fieldType: "attachment" }} value={null} />,
    );
    expect(screen.getByLabelText("Quote")).toBeDisabled();
    expect(screen.getByText("Attachment upload is not available yet.")).toBeVisible();
  });

  it("renders datetime samples as datetime-local values", () => {
    render(
      <FieldControl
        field={{ id: "when", label: "Needed at", fieldType: "datetime" }}
        value="2026-01-15T09:00:00Z"
      />,
    );
    expect(screen.getByLabelText("Needed at")).toHaveAttribute("type", "datetime-local");
    expect(screen.getByLabelText("Needed at")).toHaveValue("2026-01-15T09:00");
  });

  it("reports text changes from an enabled control", async () => {
    const onChange = vi.fn();
    render(
      <FieldControl
        field={{ id: "title", label: "Title", fieldType: "text" }}
        value=""
        onChange={onChange}
      />,
    );
    await userEvent.type(screen.getByLabelText("Title"), "A");
    expect(onChange).toHaveBeenCalledWith("A");
  });
});
