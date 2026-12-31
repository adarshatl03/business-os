import { describe, expect, it } from "vitest";

import {
  documentFromDraft,
  draftFromDocument,
  emptyConditionDraft,
  validateConditionDocument,
  type ConditionEditorField,
} from "./condition-document";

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

describe("condition document editor helpers", () => {
  it("builds a typed condition and round-trips a simple draft", () => {
    const draft = emptyConditionDraft([amount, note]);
    draft.clauses[0] = {
      negated: false,
      fieldId: amount.id,
      op: "gt",
      rawValue: "50000.00",
    };
    const document = documentFromDraft(draft, [amount, note]);
    expect(document).toEqual({
      formatVersion: 1,
      expression: {
        op: "gt",
        left: { fieldId: amount.id },
        right: { type: "currency", value: "50000.00" },
      },
    });
    expect(draftFromDocument(document, [amount, note])).toEqual({
      combine: "and",
      clauses: [
        {
          negated: false,
          fieldId: amount.id,
          op: "gt",
          rawValue: "50000.00",
        },
      ],
    });
  });

  it("rejects unknown fields and script-like documents", () => {
    expect(() =>
      validateConditionDocument(
        {
          formatVersion: 1,
          expression: {
            op: "eq",
            left: { fieldId: "99999999-9999-4999-8999-999999999999" },
            right: { type: "text", value: "x" },
          },
        },
        [amount, note],
      ),
    ).toThrow();
    expect(() => validateConditionDocument("amount > 1", [amount, note])).toThrow();
  });
});
