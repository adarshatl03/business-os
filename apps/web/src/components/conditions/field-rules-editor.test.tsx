import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { FieldRulesEditor } from "./field-rules-editor";
import type { ConditionEditorField } from "@/lib/condition-document";

const amount: ConditionEditorField = {
  id: "33333333-3333-4333-8333-333333333333",
  label: "Amount",
  type: "currency",
  configuration: { currency: "INR", precision: 18, scale: 2, minValue: "0.00" },
};

const note: ConditionEditorField = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  label: "Note",
  type: "text",
  configuration: { minLength: 0, maxLength: 200, trim: true },
};

describe("FieldRulesEditor", () => {
  it("saves a validated requiredWhen rule", async () => {
    const onSave = vi.fn(async () => undefined);
    render(
      <FieldRulesEditor fields={[amount, note]} targetField={note} value={[]} onSave={onSave} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Add field rule" }));
    await userEvent.selectOptions(screen.getByLabelText("Clause 1 field"), amount.id);
    await userEvent.selectOptions(screen.getByLabelText("Clause 1 operator"), "gt");
    await userEvent.clear(screen.getByLabelText("Clause 1 value"));
    await userEvent.type(screen.getByLabelText("Clause 1 value"), "50000.00");
    await userEvent.click(screen.getByRole("button", { name: "Save field rules" }));
    expect(onSave).toHaveBeenCalledWith([
      {
        kind: "requiredWhen",
        condition: {
          formatVersion: 1,
          expression: {
            op: "gt",
            left: { fieldId: amount.id },
            right: { type: "currency", value: "50000.00" },
          },
        },
      },
    ]);
    expect(await screen.findByRole("status")).toHaveTextContent("Field rules saved.");
  });

  it("rejects an invalid condition instead of saving", async () => {
    const onSave = vi.fn(async () => undefined);
    render(
      <FieldRulesEditor fields={[amount, note]} targetField={note} value={[]} onSave={onSave} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Add field rule" }));
    await userEvent.selectOptions(screen.getByLabelText("Clause 1 field"), amount.id);
    await userEvent.clear(screen.getByLabelText("Clause 1 value"));
    await userEvent.type(screen.getByLabelText("Clause 1 value"), "not-money");
    await userEvent.click(screen.getByRole("button", { name: "Save field rules" }));
    expect(onSave).not.toHaveBeenCalled();
    await waitFor(() => {
      expect(screen.getAllByRole("alert").length).toBeGreaterThan(0);
    });
  });
});
