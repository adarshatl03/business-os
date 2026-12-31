import { describe, expect, it } from "vitest";

import {
  evaluateRuntimeFields,
  filterLayoutByVisibleFields,
  RECURSIVE_RULE_ERROR,
} from "@/lib/form-field-rules";

const titleId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1";
const notesId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2";

function eqTitle(value: string) {
  return {
    formatVersion: 1,
    expression: {
      op: "eq",
      left: { fieldId: titleId },
      right: { type: "text", value },
    },
  };
}

const fields = [
  {
    id: titleId,
    fieldType: "text",
    required: false,
    readOnly: false,
    validation: [{ kind: "readOnlyWhen", condition: eqTitle("Lock title") }],
  },
  {
    id: notesId,
    fieldType: "text",
    required: false,
    readOnly: false,
    validation: [
      { kind: "visibleWhen", condition: eqTitle("Show notes") },
      { kind: "requiredWhen", condition: eqTitle("Show notes") },
      {
        kind: "constraint",
        condition: {
          formatVersion: 1,
          expression: {
            op: "ne",
            left: { fieldId: notesId },
            right: { type: "text", value: "" },
          },
        },
        message: "Notes cannot be blank when shown.",
      },
    ],
  },
];

describe("form field rules", () => {
  it("hides, requires, locks and constrains fields in a stable order", () => {
    const hidden = evaluateRuntimeFields(fields, { [titleId]: "Draft title", [notesId]: "" });
    expect(hidden.find((field) => field.id === notesId)?.visible).toBe(false);

    const shown = evaluateRuntimeFields(fields, { [titleId]: "Show notes", [notesId]: "" });
    const notes = shown.find((field) => field.id === notesId);
    expect(notes?.visible).toBe(true);
    expect(notes?.required).toBe(true);
    expect(notes?.constraintError).toBe("Notes cannot be blank when shown.");

    const locked = evaluateRuntimeFields(fields, { [titleId]: "Lock title", [notesId]: "Keep" });
    expect(locked.find((field) => field.id === titleId)?.readOnly).toBe(true);
  });

  it("rejects recursive visibility rules", () => {
    expect(() =>
      evaluateRuntimeFields(
        [
          {
            id: titleId,
            fieldType: "text",
            validation: [
              {
                kind: "visibleWhen",
                condition: {
                  formatVersion: 1,
                  expression: {
                    op: "eq",
                    left: { fieldId: notesId },
                    right: { type: "text", value: "show" },
                  },
                },
              },
            ],
          },
          {
            id: notesId,
            fieldType: "text",
            validation: [{ kind: "visibleWhen", condition: eqTitle("show") }],
          },
        ],
        {},
      ),
    ).toThrow(RECURSIVE_RULE_ERROR);
  });

  it("filters layout nodes for currently hidden fields", () => {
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
    const filtered = filterLayoutByVisibleFields(layout, new Set([titleId]));
    expect(filtered[0]?.kind).toBe("section");
    if (filtered[0]?.kind === "section") {
      expect(filtered[0].children).toHaveLength(1);
    }
  });
});
