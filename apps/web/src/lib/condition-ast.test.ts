import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import {
  CONDITION_FORMAT_VERSION,
  conditionTypeForField,
  evaluateConditionDocument,
  operatorsForConditionType,
  parseConditionAst,
  parseConditionDocument,
  previewConditionDocument,
} from "./condition-ast";
import type { QueryField } from "./query-ast";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/condition-ast.v1.json"), "utf8"),
) as {
  formatVersion: number;
  sharedAst: string;
  fields: QueryField[];
  operatorsByQueryType: Record<string, string[]>;
  validDocuments: Array<{ name: string; input: unknown; canonical: unknown }>;
  invalidDocuments: Array<{ name: string; input: unknown }>;
  validAsts: Array<{ name: string; input: unknown; canonical?: unknown }>;
  invalidAsts: Array<{ name: string; input: unknown }>;
  evaluations: Array<{
    name: string;
    document: unknown;
    payload: Record<string, unknown>;
    result: boolean;
  }>;
};

describe("condition AST fixture", () => {
  it("matches the shared v1 operator allowlist", () => {
    expect(fixture.formatVersion).toBe(CONDITION_FORMAT_VERSION);
    expect(fixture.sharedAst).toBe("query-ast.v1.json");
    for (const field of fixture.fields) {
      const queryType = conditionTypeForField(field.type);
      expect(operatorsForConditionType(queryType)).toEqual(
        [...fixture.operatorsByQueryType[queryType]].sort(),
      );
    }
  });

  it("accepts valid documents and rejects invalid ones", () => {
    for (const testCase of fixture.validDocuments) {
      expect(parseConditionDocument(testCase.input, fixture.fields)).toEqual(testCase.canonical);
    }
    for (const testCase of fixture.invalidDocuments) {
      expect(() => parseConditionDocument(testCase.input, fixture.fields)).toThrow();
    }
  });

  it("parses the shared query-language ASTs", () => {
    for (const testCase of fixture.validAsts) {
      const parsed = parseConditionAst(testCase.input, fixture.fields);
      if (testCase.canonical) {
        expect(parsed).toEqual(testCase.canonical);
      }
    }
    for (const testCase of fixture.invalidAsts) {
      expect(() => parseConditionAst(testCase.input, fixture.fields)).toThrow();
    }
  });

  it("evaluates versioned condition documents", () => {
    for (const testCase of fixture.evaluations) {
      expect(evaluateConditionDocument(testCase.document, testCase.payload, fixture.fields)).toBe(
        testCase.result,
      );
      expect(previewConditionDocument(testCase.document, testCase.payload, fixture.fields)).toBe(
        testCase.result,
      );
    }
  });

  it("rejects script expressions in preview", () => {
    expect(() =>
      previewConditionDocument(
        { formatVersion: 1, expression: "payload.title == 'Paper'" },
        {},
        fixture.fields,
      ),
    ).toThrow();
  });

  it("returns clear errors for invalid types, operators and oversized lists", () => {
    expect(() =>
      parseConditionDocument(
        {
          formatVersion: 1,
          expression: {
            op: "eq",
            left: { fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1" },
            right: { type: "integer", value: 1 },
          },
        },
        fixture.fields,
      ),
    ).toThrow("Condition literals must match the field type.");
    expect(() =>
      parseConditionAst(
        {
          op: "regex",
          left: { fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1" },
          right: { type: "text", value: "Paper" },
        },
        fixture.fields,
      ),
    ).toThrow("Enter an allowlisted condition operator.");
    expect(() =>
      parseConditionAst(
        {
          op: "in",
          left: { fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1" },
          right: {
            type: "text",
            value: Array.from({ length: 51 }, (_, index) => `value-${index}`),
          },
        },
        fixture.fields,
      ),
    ).toThrow("in lists accept at most 50 values.");
  });
});
