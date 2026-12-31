import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/numeric-field-family.v1.json"),
    "utf8",
  ),
) as {
  definitions: Array<{ type: string; configuration: Record<string, unknown> }>;
  invalidDefinitions: Array<{ type: string }>;
  values: Array<{ type: string; valid: boolean }>;
  calculations: Array<{ operator: string; valid: boolean; canonical: string | null }>;
};

describe("numeric field family fixture", () => {
  it("covers integer, decimal, currency and percentage definitions", () => {
    expect(fixture.definitions.map((item) => item.type)).toEqual([
      "integer",
      "decimal",
      "currency",
      "percentage",
    ]);
    expect(fixture.definitions[2]?.configuration).toEqual({
      currency: "INR",
      precision: 18,
      scale: 2,
      minValue: "0.00",
    });
    expect(fixture.invalidDefinitions.length).toBeGreaterThan(0);
    expect(fixture.values.some((item) => item.valid)).toBe(true);
    expect(fixture.values.some((item) => !item.valid)).toBe(true);
    expect(fixture.calculations).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          operator: "add",
          valid: true,
          canonical: "50000.00",
        }),
      ]),
    );
  });
});
