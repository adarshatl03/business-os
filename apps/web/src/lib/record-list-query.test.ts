import { describe, expect, it } from "vitest";

import {
  combineQueryFilters,
  emptyRecordListQuery,
  equalityFilter,
  hasRecordListOverrides,
  parseRecordListQuery,
  recordListHref,
  normalizeColumnIds,
  resolveQueryFilter,
  resolveQuerySort,
  resolveVisibleColumnIds,
  serializeRecordListQuery,
} from "./record-list-query";

describe("record list query URL state", () => {
  it("round-trips search, sort, filter, cursor and page size", () => {
    const parsed = parseRecordListQuery(
      new URLSearchParams(
        "q=paper&sort=field-1&direction=desc&filterField=field-1&filterValue=Printer&cursor=abc&pageSize=25",
      ),
    );
    expect(parsed).toEqual({
      search: "paper",
      sortFieldId: "field-1",
      sortDirection: "desc",
      filterFieldId: "field-1",
      filterValue: "Printer",
      cursor: "abc",
      pageSize: 25,
      columnIds: [],
      savedFilterId: "",
    });
    expect(serializeRecordListQuery(parsed).toString()).toBe(
      "q=paper&sort=field-1&direction=desc&filterField=field-1&filterValue=Printer&cursor=abc&pageSize=25",
    );
    const withColumns = parseRecordListQuery(new URLSearchParams("columns=title,amount,title"));
    expect(withColumns.columnIds).toEqual(["title", "amount"]);
    expect(serializeRecordListQuery(withColumns).toString()).toBe("columns=title%2Camount");
    const withSaved = parseRecordListQuery(
      new URLSearchParams("savedFilter=11111111-1111-4111-8111-111111111111"),
    );
    expect(withSaved.savedFilterId).toBe("11111111-1111-4111-8111-111111111111");
    expect(serializeRecordListQuery(withSaved).toString()).toBe(
      "savedFilter=11111111-1111-4111-8111-111111111111",
    );
    expect(parseRecordListQuery(new URLSearchParams("savedFilter=not-a-uuid")).savedFilterId).toBe(
      "",
    );
  });

  it("falls back to defaults for invalid page size and empty reset state", () => {
    expect(parseRecordListQuery(new URLSearchParams("pageSize=500")).pageSize).toBe(50);
    expect(serializeRecordListQuery(emptyRecordListQuery()).toString()).toBe("");
    expect(recordListHref("/records", emptyRecordListQuery())).toBe("/records");
    expect(hasRecordListOverrides(emptyRecordListQuery())).toBe(false);
    expect(hasRecordListOverrides({ ...emptyRecordListQuery(), search: "paper" })).toBe(true);
    expect(hasRecordListOverrides({ ...emptyRecordListQuery(), columnIds: ["title"] })).toBe(true);
    expect(
      hasRecordListOverrides({
        ...emptyRecordListQuery(),
        savedFilterId: "11111111-1111-4111-8111-111111111111",
      }),
    ).toBe(true);
  });

  it("keeps at least the default readable columns when URL visibility is empty or unknown", () => {
    expect(resolveVisibleColumnIds(["title", "amount"], [])).toEqual(["title", "amount"]);
    expect(resolveVisibleColumnIds(["title", "amount"], ["missing"])).toEqual(["title", "amount"]);
    expect(resolveVisibleColumnIds(["title", "amount"], ["amount", "title"])).toEqual([
      "amount",
      "title",
    ]);
    expect(normalizeColumnIds(["title", "amount"], ["title", "amount"])).toEqual([]);
    expect(normalizeColumnIds(["title", "amount"], ["amount"])).toEqual(["amount"]);
  });

  it("builds typed equality filters and combines them with the view filter", () => {
    const extra = equalityFilter({ id: "amount", fieldType: "currency" }, "12.50");
    expect(extra).toEqual({
      op: "eq",
      left: { fieldId: "amount" },
      right: { type: "currency", value: "12.50" },
    });
    expect(combineQueryFilters({ op: "eq", left: { fieldId: "status" } }, extra)).toEqual({
      op: "and",
      args: [{ op: "eq", left: { fieldId: "status" } }, extra],
    });
    expect(equalityFilter({ id: "flag", fieldType: "boolean" }, "maybe")).toBeNull();
    expect(equalityFilter({ id: "needed", fieldType: "time" }, "09:30")).toEqual({
      op: "eq",
      left: { fieldId: "needed" },
      right: { type: "time", value: "09:30:00" },
    });
  });

  it("keeps view sort unless the URL names a sortable readable field", () => {
    const fields = [
      { id: "title", fieldType: "text" },
      { id: "tags", fieldType: "multi_select" },
    ];
    expect(
      resolveQuerySort(
        { ...emptyRecordListQuery(), sortFieldId: "title", sortDirection: "desc" },
        [{ fieldId: "title", direction: "asc" }],
        fields,
      ),
    ).toEqual([{ fieldId: "title", direction: "desc" }]);
    expect(
      resolveQuerySort(
        { ...emptyRecordListQuery(), sortFieldId: "tags" },
        [{ fieldId: "title", direction: "asc" }],
        fields,
      ),
    ).toEqual([{ fieldId: "title", direction: "asc" }]);
  });

  it("rejects invalid extra filters without dropping the view filter", () => {
    const viewFilter = { op: "eq", left: { fieldId: "status" } };
    expect(
      resolveQueryFilter(
        { ...emptyRecordListQuery(), filterFieldId: "amount", filterValue: "nope" },
        viewFilter,
        [{ id: "amount", fieldType: "currency" }],
      ),
    ).toEqual({ filter: viewFilter, error: "Enter a valid filter value." });
  });
});
