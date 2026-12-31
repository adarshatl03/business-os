import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseFormDefinition } from "./form-definition";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/form-definition.v1.json"), "utf8"),
) as {
  formatVersion: number;
  valid: Record<string, unknown>;
  invalid: Array<{ id: string; document: Record<string, unknown> }>;
};

describe("form definition fixture", () => {
  it("parses the shared valid layout and rejects invalid documents", () => {
    expect(fixture.formatVersion).toBe(1);
    const parsed = parseFormDefinition(fixture.valid);
    expect(parsed.formId).toBe("55555555-5555-4555-8555-555555555555");
    expect(parsed.entityId).toBe("33333333-3333-4333-8333-333333333333");
    expect(parsed.layout[0]?.kind).toBe("section");
    expect(parsed.modes).toEqual(["create", "edit", "view"]);
    for (const item of fixture.invalid) {
      expect(() => parseFormDefinition(item.document), item.id).toThrow();
    }
  });
});
