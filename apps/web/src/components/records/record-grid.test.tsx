import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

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
});
