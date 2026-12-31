import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/migration-preview.v1.json"), "utf8"),
) as {
  formatVersion: number;
  previewPath: string;
  approvePath: string;
  issueCodes: string[];
  backfillActions: string[];
  omitsRecordIds: boolean;
};

describe("migration preview fixture", () => {
  it("lists dry-run routes, issue codes and disclosure limits", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.previewPath).toContain("/migrations/preview");
    expect(fixture.approvePath).toContain("/approve");
    expect(fixture.issueCodes).toContain("REQUIRED");
    expect(fixture.backfillActions).toContain("backfill");
    expect(fixture.omitsRecordIds).toBe(true);
  });
});
