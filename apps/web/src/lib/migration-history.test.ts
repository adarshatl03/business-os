import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/migration-history.v1.json"), "utf8"),
) as {
  formatVersion: number;
  listPath: string;
  detailPath: string;
  statuses: string[];
  progressComplete: number;
  omitsRecordIds: boolean;
  requiredGrant: string;
};

describe("migration history fixture", () => {
  it("lists history routes, statuses and disclosure limits", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.listPath).toContain("/migrations/history");
    expect(fixture.detailPath).toContain("/migrations/history/{runId}");
    expect(fixture.statuses).toEqual(["running", "succeeded", "failed"]);
    expect(fixture.progressComplete).toBe(100);
    expect(fixture.omitsRecordIds).toBe(true);
    expect(fixture.requiredGrant).toBe("application.configure");
  });
});
