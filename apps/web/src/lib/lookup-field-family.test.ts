import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/lookup-field-family.v1.json"),
    "utf8",
  ),
) as {
  definitions: Array<{ type: string; configuration: Record<string, unknown> }>;
  invalidDefinitions: Array<{ type: string }>;
  values: Array<{ type: string; valid: boolean }>;
};

describe("lookup field family fixture", () => {
  it("covers user and record lookup definitions", () => {
    expect(fixture.definitions.map((item) => item.type)).toEqual(["user", "lookup"]);
    expect(fixture.definitions[1]?.configuration).toEqual({
      targetEntityId: "33333333-3333-4333-8333-333333333333",
    });
    expect(fixture.invalidDefinitions.length).toBeGreaterThan(0);
    expect(fixture.values.some((item) => item.valid)).toBe(true);
    expect(fixture.values.some((item) => !item.valid)).toBe(true);
  });
});
