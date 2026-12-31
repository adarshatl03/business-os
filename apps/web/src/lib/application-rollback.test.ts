import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const rollback = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/application-rollback.v1.json"),
    "utf8",
  ),
) as {
  formatVersion: number;
  rewritesRecordData: boolean;
  rewritesPublishedSnapshots: boolean;
  requiresCompatibleRecords: boolean;
};

describe("application rollback fixture", () => {
  it("defines compatible republish without rewriting records or snapshots", () => {
    expect(rollback.formatVersion).toBe(1);
    expect(rollback.rewritesRecordData).toBe(false);
    expect(rollback.rewritesPublishedSnapshots).toBe(false);
    expect(rollback.requiresCompatibleRecords).toBe(true);
  });
});
