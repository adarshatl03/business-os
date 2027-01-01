import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseViewDefinition } from "./view-definition";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/view-definition.v1.json"), "utf8"),
) as {
  formatVersion: number;
  valid: Record<string, unknown>;
  invalid: Array<{ id: string; document: Record<string, unknown> }>;
};

describe("view definition fixture", () => {
  it("parses the shared valid view and rejects invalid documents", () => {
    expect(fixture.formatVersion).toBe(1);
    const parsed = parseViewDefinition(fixture.valid);
    expect(parsed.viewId).toBe("66666666-6666-4666-8666-666666666666");
    expect(parsed.entityId).toBe("33333333-3333-4333-8333-333333333333");
    expect(parsed.kind).toBe("grid");
    expect(parsed.columns).toHaveLength(2);
    expect(parsed.actions).toEqual(["create", "edit", "view"]);
    for (const item of fixture.invalid) {
      expect(() => parseViewDefinition(item.document), item.id).toThrow();
    }
  });
});
