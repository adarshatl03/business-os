import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/attachment-field-family.v1.json"),
    "utf8",
  ),
) as {
  definitions: Array<{ type: string; configuration: Record<string, unknown> }>;
  invalidDefinitions: Array<{ type: string }>;
};

describe("attachment field family fixture", () => {
  it("covers file and image attachment definitions", () => {
    expect(fixture.definitions.map((item) => item.type)).toEqual(["attachment", "attachment"]);
    expect(fixture.definitions[0]?.configuration).toEqual({
      kind: "file",
      allowedTypes: ["application/pdf", "image/png", "image/jpeg"],
      maxFiles: 5,
      maxFileBytes: 10485760,
    });
    expect(fixture.definitions[1]?.configuration.kind).toBe("image");
    expect(fixture.invalidDefinitions.length).toBeGreaterThan(0);
  });
});
