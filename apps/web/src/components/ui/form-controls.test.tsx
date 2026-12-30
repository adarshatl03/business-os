import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TextField } from "./form-controls";

describe("TextField", () => {
  it("associates the label and exposes the error", () => {
    render(<TextField label="Example field" name="example" error="Required" />);

    const input = screen.getByLabelText("Example field");
    expect(input.tagName).toBe("INPUT");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Required")).toBeInTheDocument();
  });
});
