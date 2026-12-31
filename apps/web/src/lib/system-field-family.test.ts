import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/system-field-family.v1.json"),
    "utf8",
  ),
) as {
  definitions: Array<{ type: string; configuration: Record<string, unknown> }>;
  invalidDefinitions: Array<{ type: string }>;
  values: Array<{ type: string; valid: boolean }>;
};

describe("system field family fixture", () => {
  it("covers IDs, audit fields, auto-number and workflow status", () => {
    expect(fixture.definitions.map((item) => item.type)).toEqual([
      "record_id",
      "created_at",
      "updated_at",
      "created_by",
      "updated_by",
      "auto_number",
      "workflow_status",
    ]);
    expect(fixture.definitions[5]?.configuration).toEqual({
      prefix: "PR-",
      pad: 4,
    });
    expect(fixture.invalidDefinitions.length).toBeGreaterThan(0);
    expect(fixture.values.some((item) => item.valid)).toBe(true);
    expect(fixture.values.some((item) => !item.valid)).toBe(true);
  });
});
