import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/field-dependencies.v1.json"), "utf8"),
) as {
  formatVersion: number;
  scans: string[];
};

describe("field dependency fixture", () => {
  it("lists the surfaces scanned for field ID references", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.scans).toEqual([
      "rules",
      "forms",
      "views",
      "lookupLinks",
      "workflows",
      "permissions",
      "templates",
      "savedFilters",
    ]);
  });
});
