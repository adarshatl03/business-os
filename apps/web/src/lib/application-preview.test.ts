import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const preview = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/application-preview.v1.json"),
    "utf8",
  ),
) as {
  formatVersion: number;
  modes: string[];
  defaultMode: string;
  mutatesLiveRecords: boolean;
};

describe("application preview fixture", () => {
  it("defaults to synthetic isolation and never mutates live records", () => {
    expect(preview.formatVersion).toBe(1);
    expect(preview.modes).toEqual(["synthetic", "live"]);
    expect(preview.defaultMode).toBe("synthetic");
    expect(preview.mutatesLiveRecords).toBe(false);
  });
});
