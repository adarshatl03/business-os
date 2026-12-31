import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import {
  evaluateQueryAst,
  operatorsForQueryType,
  parseQueryAst,
  queryTypeForField,
  type QueryField,
} from "./query-ast";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/query-ast.v1.json"), "utf8"),
) as {
  formatVersion: number;
  fields: QueryField[];
  operatorsByQueryType: Record<string, string[]>;
  validAsts: Array<{ name: string; input: unknown; canonical?: unknown }>;
  invalidAsts: Array<{ name: string; input: unknown }>;
  evaluations: Array<{
    name: string;
    ast: unknown;
    payload: Record<string, unknown>;
    result: boolean;
  }>;
};

describe("query AST fixture", () => {
  it("allowlists operators per query type", () => {
    expect(fixture.formatVersion).toBe(1);
    for (const field of fixture.fields) {
      const queryType = queryTypeForField(field.type);
      expect(operatorsForQueryType(queryType)).toEqual(
        [...fixture.operatorsByQueryType[queryType]].sort(),
      );
    }
    expect(operatorsForQueryType("null_only")).toEqual(["is_missing", "is_null"]);
  });

  it("accepts valid nested ASTs and rejects invalid ones", () => {
    for (const testCase of fixture.validAsts) {
      const parsed = parseQueryAst(testCase.input, fixture.fields);
      if (testCase.canonical) {
        expect(parsed).toEqual(testCase.canonical);
      }
    }
    for (const testCase of fixture.invalidAsts) {
      expect(() => parseQueryAst(testCase.input, fixture.fields)).toThrow();
    }
  });

  it("evaluates explicit AND/OR nesting without flattening", () => {
    const nested = parseQueryAst(fixture.validAsts[0]?.input, fixture.fields);
    expect(nested.op).toBe("and");
    expect(nested.args?.[1]?.op).toBe("or");
    for (const testCase of fixture.evaluations) {
      expect(evaluateQueryAst(testCase.ast, testCase.payload, fixture.fields)).toBe(
        testCase.result,
      );
    }
  });

  it("rejects product depth and node caps", () => {
    let nested: unknown = {
      op: "eq",
      left: { fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1" },
      right: { type: "text", value: "Paper" },
    };
    for (let index = 0; index < 10; index += 1) {
      nested = { op: "not", args: [nested] };
    }
    expect(() => parseQueryAst(nested, fixture.fields)).toThrow();
    const wide = {
      op: "or",
      args: Array.from({ length: 100 }, (_, index) => ({
        op: "eq",
        left: { fieldId: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1" },
        right: { type: "text", value: `Paper ${index}` },
      })),
    };
    expect(() => parseQueryAst(wide, fixture.fields)).toThrow();
  });

  it("rejects oversized in lists", () => {
    expect(() =>
      parseQueryAst(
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
