import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { neutralizeSpreadsheetCell } from "./spreadsheet";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/spreadsheet-cells.v1.json"), "utf8"),
) as {
  formatVersion: number;
  dangerousPrefixes: string[];
  cases: Array<{ value: string; preserveNumeric: boolean; expected: string }>;
};

describe("spreadsheet cell fixture", () => {
  it("neutralizes dangerous prefixes and preserves numeric cells when asked", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.dangerousPrefixes).toEqual(["=", "+", "-", "@", "\t", "\r"]);
    for (const item of fixture.cases) {
      expect(neutralizeSpreadsheetCell(item.value, item.preserveNumeric)).toBe(item.expected);
    }
  });
});
