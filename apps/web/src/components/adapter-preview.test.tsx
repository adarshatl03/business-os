import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { AdapterPreview } from "./adapter-preview";

describe("AdapterPreview", () => {
  it("shows validation errors for an empty submit", async () => {
    const user = userEvent.setup();
    render(<AdapterPreview />);

    await user.click(screen.getByRole("button", { name: "Preview control" }));

    expect(await screen.findByText("Enter at least 3 characters.")).toBeInTheDocument();
    expect(screen.getByText("Choose a category.")).toBeInTheDocument();
    expect(screen.getByText("Confirm the synthetic preview.")).toBeInTheDocument();
  });

  it("updates the live summary after a valid submit", async () => {
    const user = userEvent.setup();
    render(<AdapterPreview />);

    await user.type(screen.getByLabelText("Example field"), "Synthetic office chairs");
    await user.selectOptions(screen.getByLabelText("Category"), "equipment");
    await user.click(screen.getByLabelText("This is a synthetic preview"));
    await user.click(screen.getByRole("button", { name: "Preview control" }));

    expect(screen.getByText("Synthetic office chairs")).toBeInTheDocument();
    expect(screen.getByText("equipment")).toBeInTheDocument();
    expect(screen.getByText("yes")).toBeInTheDocument();
  });
});
