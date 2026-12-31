import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ConditionEditor } from "./condition-editor";
import type { ConditionEditorField } from "@/lib/condition-document";

const amount: ConditionEditorField = {
  id: "33333333-3333-4333-8333-333333333333",
  label: "Amount",
  type: "currency",
  configuration: { currency: "INR", precision: 18, scale: 2, minValue: "0.00" },
};

describe("ConditionEditor", () => {
  it("emits a validated currency comparison", async () => {
    const onChange = vi.fn();
    render(<ConditionEditor idPrefix="test" fields={[amount]} value={null} onChange={onChange} />);
    await userEvent.selectOptions(screen.getByLabelText("Clause 1 operator"), "gt");
    await userEvent.clear(screen.getByLabelText("Clause 1 value"));
    await userEvent.type(screen.getByLabelText("Clause 1 value"), "50000.00");
    expect(onChange).toHaveBeenLastCalledWith(
      {
        formatVersion: 1,
        expression: {
          op: "gt",
          left: { fieldId: amount.id },
          right: { type: "currency", value: "50000.00" },
        },
      },
      null,
    );
  });

  it("reports an invalid currency literal before save", async () => {
    const onChange = vi.fn();
    render(
      <ConditionEditor idPrefix="invalid" fields={[amount]} value={null} onChange={onChange} />,
    );
    await userEvent.clear(screen.getByLabelText("Clause 1 value"));
    await userEvent.type(screen.getByLabelText("Clause 1 value"), "12.345");
    expect(await screen.findByRole("alert")).toBeVisible();
    expect(onChange).toHaveBeenLastCalledWith(null, expect.any(String));
  });
});
