import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const manifest = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/application-manifest.v1.json"),
    "utf8",
  ),
) as {
  formatVersion: number;
  applicationId: string;
  applicationVersionId: string;
  entityVersions: unknown[];
  formVersions: unknown[];
  formSelections: unknown[];
  viewVersions: unknown[];
  workflowVersions: unknown[];
  ruleVersions: unknown[];
  navigation: Array<{ label: string; viewId: string; order: number }>;
};

describe("published application manifest fixture", () => {
  it("matches the v1 snapshot keys used by the API validator", () => {
    expect(Object.keys(manifest).sort()).toEqual([
      "applicationId",
      "applicationVersionId",
      "entityVersions",
      "formSelections",
      "formVersions",
      "formatVersion",
      "navigation",
      "ruleVersions",
      "viewVersions",
      "workflowVersions",
    ]);
    expect(manifest.formatVersion).toBe(1);
    expect(manifest.navigation[0]).toEqual({
      label: "Requests",
      viewId: "77777777-7777-4777-8777-777777777777",
      order: 10,
    });
  });
});
