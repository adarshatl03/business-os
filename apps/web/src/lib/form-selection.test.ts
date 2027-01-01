import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseFormSelection } from "./form-selection";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/form-selection.v1.json"), "utf8"),
) as {
  formatVersion: number;
  valid: Record<string, unknown>;
  invalid: Array<{ id: string; document: Record<string, unknown> }>;
};

describe("form selection fixture", () => {
  it("parses the shared valid selection and rejects invalid documents", () => {
    expect(fixture.formatVersion).toBe(1);
    const parsed = parseFormSelection(fixture.valid);
    expect(parsed.actions.create).toBe("55555555-5555-4555-8555-555555555555");
    expect(parsed.actions.view).toBeNull();
    expect(parsed.views[0]?.viewId).toBe("77777777-7777-4777-8777-777777777777");
    for (const item of fixture.invalid) {
      expect(() => parseFormSelection(item.document), item.id).toThrow();
    }
  });
});
