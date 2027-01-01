import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { syntheticSampleValue } from "./form-synthetic-samples";

const fixture = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/form-synthetic-samples.v1.json"),
    "utf8",
  ),
) as {
  formatVersion: number;
  cases: Array<{
    id: string;
    fieldType: string;
    configuration: Record<string, unknown>;
    options: Array<{ id: string; label: string }>;
    sampleValue: unknown;
  }>;
};

describe("form synthetic samples", () => {
  it("matches the shared sample fixture", () => {
    expect(fixture.formatVersion).toBe(1);
    for (const item of fixture.cases) {
      expect(syntheticSampleValue(item), item.id).toEqual(item.sampleValue);
    }
  });
});
