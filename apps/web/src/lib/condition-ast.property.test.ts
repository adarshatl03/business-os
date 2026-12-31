import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import {
  evaluateConditionDocument,
  parseConditionDocument,
  type ConditionDocument,
} from "./condition-ast";
import type { QueryAstNode, QueryField } from "./query-ast";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/condition-ast.v1.json"), "utf8"),
) as { fields: QueryField[] };

const TEXT_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1";
const INTEGER_ID = "22222222-2222-4222-8222-222222222222";
const BOOLEAN_ID = "66666666-6666-4666-8666-666666666666";
const SEED = 20261230;

function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state += 0x6d2b79f5;
    let next = state;
    next = Math.imul(next ^ (next >>> 15), next | 1);
    next ^= next + Math.imul(next ^ (next >>> 7), next | 61);
    return ((next ^ (next >>> 14)) >>> 0) / 4294967296;
  };
}

function pick<T>(random: () => number, items: T[]): T {
  return items[Math.floor(random() * items.length)] as T;
}

function predicate(random: () => number): QueryAstNode {
  const kind = Math.floor(random() * 3);
  if (kind === 0) {
    return {
      op: "eq",
      left: { fieldId: TEXT_ID },
      right: { type: "text", value: pick(random, ["Paper", "Ink", "Bond"]) },
    };
  }
  if (kind === 1) {
    return {
      op: "gte",
      left: { fieldId: INTEGER_ID },
      right: { type: "integer", value: 1 + Math.floor(random() * 10000) },
    };
  }
  return {
    op: pick(random, ["is_null", "is_missing"]),
    left: { fieldId: BOOLEAN_ID },
  };
}

function expression(random: () => number, depth: number): QueryAstNode {
  if (depth <= 1 || random() < 0.45) {
    return predicate(random);
  }
  const kind = Math.floor(random() * 3);
  if (kind === 0) {
    return { op: "not", args: [expression(random, depth - 1)] };
  }
  return {
    op: kind === 1 ? "and" : "or",
    args: [expression(random, depth - 1), expression(random, depth - 1)],
  };
}

function documentFrom(node: QueryAstNode): ConditionDocument {
  return { formatVersion: 1, expression: node };
}

describe("condition property checks", () => {
  it("evaluates nested generated expressions and rejects malformed documents", () => {
    const random = mulberry32(SEED);
    for (let index = 0; index < 40; index += 1) {
      const generated = documentFrom(expression(random, 3));
      expect(parseConditionDocument(generated, fixture.fields).formatVersion).toBe(1);
      const payload = {
        [TEXT_ID]: pick(random, ["Paper", "Ink", "Bond", ""]),
        [INTEGER_ID]: 50,
        [BOOLEAN_ID]: false,
      };
      const result = evaluateConditionDocument(generated, payload, fixture.fields);
      expect(typeof result).toBe("boolean");
      const negated = documentFrom({
        op: "not",
        args: [{ op: "not", args: [generated.expression] }],
      });
      expect(evaluateConditionDocument(negated, payload, fixture.fields)).toBe(result);
    }
    expect(() => parseConditionDocument("payload.title == 'Paper'", fixture.fields)).toThrow();
    expect(() =>
      parseConditionDocument({ formatVersion: 1, expression: { op: "regex" } }, fixture.fields),
    ).toThrow();
    expect(
      evaluateConditionDocument(
        {
          formatVersion: 1,
          expression: {
            op: "eq",
            left: { fieldId: TEXT_ID },
            right: { type: "text", value: "Paper" },
          },
        },
        { [TEXT_ID]: null },
        fixture.fields,
      ),
    ).toBe(false);
  });
});
