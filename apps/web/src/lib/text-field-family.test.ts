import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/text-field-family.v1.json"), "utf8"),
) as {
  definitions: Array<{ type: string; configuration: Record<string, unknown> }>;
  invalidDefinitions: Array<{ type: string }>;
  values: Array<{ type: string; valid: boolean }>;
};

describe("text field family fixture", () => {
  it("covers single-line, multiline, email, URL and phone definitions", () => {
    expect(fixture.definitions.map((item) => item.type)).toEqual([
      "text",
      "multiline",
      "email",
      "url",
      "phone",
    ]);
    expect(fixture.definitions[0]?.configuration).toEqual({
      minLength: 1,
      maxLength: 200,
      trim: true,
      pattern: "^[A-Za-z ]+$",
    });
    expect(fixture.invalidDefinitions.length).toBeGreaterThan(0);
    expect(fixture.values.some((item) => item.valid)).toBe(true);
    expect(fixture.values.some((item) => !item.valid)).toBe(true);
  });
});
