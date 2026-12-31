import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/field-alias-policy.v1.json"), "utf8"),
) as {
  formatVersion: number;
  aliasMutable: boolean;
  labelDisplayOnly: boolean;
  recordKey: string;
};

describe("field alias policy fixture", () => {
  it("keeps aliases immutable and records keyed by field ID", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.aliasMutable).toBe(false);
    expect(fixture.labelDisplayOnly).toBe(true);
    expect(fixture.recordKey).toBe("fieldId");
  });
});
