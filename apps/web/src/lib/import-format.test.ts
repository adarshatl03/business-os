import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/import-format.v1.json"), "utf8"),
) as {
  formatVersion: number;
  formats: string[];
  encodings: string[];
  limits: { maxBytes: number; maxRows: number; maxColumns: number };
  mapping: { formatVersion: number };
};

describe("import format fixture", () => {
  it("defines CSV and XLSX limits and mapping version", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.formats).toEqual(["csv", "xlsx"]);
    expect(fixture.encodings).toEqual(["utf-8", "utf-8-sig"]);
    expect(fixture.limits.maxBytes).toBe(10485760);
    expect(fixture.limits.maxRows).toBe(10000);
    expect(fixture.limits.maxColumns).toBe(100);
    expect(fixture.mapping.formatVersion).toBe(1);
  });
});
