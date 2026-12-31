import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { canonicalFieldId, fieldState } from "./record-payload";

const fixture = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/record-payload.v1.json"), "utf8"),
) as {
  fields: Array<{ id: string; type: string }>;
  states: Record<string, { present: boolean; value: unknown }>;
  validPayloads: Array<{ name: string; canonical: Record<string, unknown> }>;
  invalidPayloads: Array<{ name: string }>;
};

describe("record payload fixture", () => {
  it("defines field-id keys and distinct null, missing and empty states", () => {
    const textId = fixture.fields[0]?.id ?? "";
    expect(canonicalFieldId(textId.toUpperCase())).toBe(textId);
    expect(fieldState({}, textId)).toBe("missing");
    expect(fieldState({ [textId]: null }, textId)).toBe("null");
    expect(fieldState({ [textId]: "" }, textId)).toBe("value");
    expect(fieldState({ [fixture.fields[6]?.id ?? ""]: [] }, fixture.fields[6]?.id ?? "")).toBe(
      "value",
    );
    expect(fixture.states.missing.present).toBe(false);
    expect(fixture.states.null).toEqual({ present: true, value: null });
    expect(fixture.states.emptyString.value).toBe("");
    expect(fixture.states.emptyList.value).toEqual([]);
    const distinct = fixture.validPayloads.find(
      (item) => item.name === "null-and-empty-are-distinct",
    );
    expect(distinct?.canonical[textId]).toBe("");
    expect(distinct?.canonical[fixture.fields[2]?.id ?? ""]).toBeNull();
    expect(distinct?.canonical[fixture.fields[6]?.id ?? ""]).toEqual([]);
    expect(fixture.invalidPayloads.map((item) => item.name)).toContain("currency-json-number");
  });
});
