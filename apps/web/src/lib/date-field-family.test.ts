import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/date-field-family.v1.json"), "utf8"),
) as {
  definitions: Array<{ type: string; configuration: Record<string, unknown> }>;
  invalidDefinitions: Array<{ type: string }>;
  values: Array<{ type: string; valid: boolean }>;
  display: Array<{ timezone: string }>;
};

describe("date field family fixture", () => {
  it("covers date-only, time and UTC datetime definitions", () => {
    expect(fixture.definitions.map((item) => item.type)).toEqual(["date", "time", "datetime"]);
    expect(fixture.definitions[0]?.configuration).toEqual({
      minDate: "2027-01-01",
    });
    expect(fixture.invalidDefinitions.length).toBeGreaterThan(0);
    expect(fixture.values.some((item) => item.valid)).toBe(true);
    expect(fixture.values.some((item) => !item.valid)).toBe(true);
    expect(fixture.display[0]?.timezone).toBe("Asia/Kolkata");
  });
});
