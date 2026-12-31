import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const field = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/field-definition.v1.json"), "utf8"),
) as Record<string, unknown>;

describe("field definition fixture", () => {
  it("matches the metadata contract keys used by the API", () => {
    expect(Object.keys(field).sort()).toEqual([
      "alias",
      "configuration",
      "defaultValue",
      "description",
      "entityId",
      "id",
      "indexed",
      "label",
      "readOnly",
      "required",
      "searchable",
      "status",
      "type",
      "unique",
      "validation",
    ]);
    expect(field.type).toBe("currency");
    expect(field.status).toBe("active");
  });
});
