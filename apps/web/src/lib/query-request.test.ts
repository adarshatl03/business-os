import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { validateQueryRequest, type QueryRequestField } from "./query-request";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/query-request.v1.json"), "utf8"),
) as {
  formatVersion: number;
  fields: QueryRequestField[];
  validRequests: Array<{ name: string; input: unknown; canonical: unknown }>;
  invalidRequests: Array<{ name: string; input: unknown }>;
};

describe("query request fixture", () => {
  it("canonicalizes valid requests and rejects invalid ones", () => {
    expect(fixture.formatVersion).toBe(1);
    for (const testCase of fixture.validRequests) {
      expect(validateQueryRequest(testCase.input, fixture.fields)).toEqual(testCase.canonical);
    }
    for (const testCase of fixture.invalidRequests) {
      expect(() => validateQueryRequest(testCase.input, fixture.fields)).toThrow();
    }
  });
});
