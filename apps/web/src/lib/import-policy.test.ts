import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/import-policy.v1.json"), "utf8"),
) as {
  formatVersion: number;
  writeMode: string;
  upsert: boolean;
  matchingKey: string | null;
  uniqueCollision: string;
  atomicity: string;
  partialMode: boolean;
  commitIdempotency: string;
};

describe("import policy fixture", () => {
  it("pins create-only all-or-nothing import policy", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.writeMode).toBe("create");
    expect(fixture.upsert).toBe(false);
    expect(fixture.matchingKey).toBeNull();
    expect(fixture.uniqueCollision).toBe("reject");
    expect(fixture.atomicity).toBe("all_or_nothing");
    expect(fixture.partialMode).toBe(false);
    expect(fixture.commitIdempotency).toBe("required");
  });
});
