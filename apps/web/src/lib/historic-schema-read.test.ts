import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const fixture = JSON.parse(
  readFileSync(
    path.resolve(__dirname, "../../../../contracts/historic-schema-read.v1.json"),
    "utf8",
  ),
) as {
  formatVersion: number;
  recordSchemaVersion: string;
  readInterpretation: string;
  currentLabelsWhereIdsExist: boolean;
  archivedFieldValuesRemainReadable: boolean;
  writeSchemaVersion: string;
  successfulWritePinsCurrentSchema: boolean;
  writesRetainArchivedValues: boolean;
  readsDuringMigration: string;
  migrationPinsLiveRecords: boolean;
};

describe("historic schema read fixture", () => {
  it("pins record schema versions and interprets historic reads", () => {
    expect(fixture.formatVersion).toBe(1);
    expect(fixture.recordSchemaVersion).toBe("pinned");
    expect(fixture.readInterpretation).toBe("stored schemaVersionId");
    expect(fixture.currentLabelsWhereIdsExist).toBe(true);
    expect(fixture.archivedFieldValuesRemainReadable).toBe(true);
    expect(fixture.writeSchemaVersion).toBe("currentPublished");
    expect(fixture.successfulWritePinsCurrentSchema).toBe(true);
    expect(fixture.writesRetainArchivedValues).toBe(true);
    expect(fixture.readsDuringMigration).toBe("lastCommittedPublishedPointer");
    expect(fixture.migrationPinsLiveRecords).toBe(true);
  });
});
