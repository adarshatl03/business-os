import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/schema-changes.v1.json"), "utf8"),
) as {
  formatVersion: number;
  classes: string[];
  compatibleKinds: string[];
  migrationRequiredKinds: string[];
  blockedKinds: string[];
};

describe("schema change fixture", () => {
  it("lists compatible, migration-required and blocked classes", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.classes).toEqual(["compatible", "migration_required", "blocked"]);
    expect(fixture.compatibleKinds).toContain("display");
    expect(fixture.migrationRequiredKinds).toContain("typeChange");
    expect(fixture.blockedKinds).toEqual(["archiveReferencedField"]);
  });
});
