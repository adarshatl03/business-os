import { queryTypeForField } from "@/lib/query-ast";

export const DEFAULT_RECORD_PAGE_SIZE = 50;
export const MAX_RECORD_PAGE_SIZE = 100;
export const MAX_RECORD_SEARCH_LENGTH = 200;
export const RECORD_PAGE_SIZE_OPTIONS = [25, 50, 100] as const;

export type RecordListQueryState = {
  search: string;
  sortFieldId: string;
  sortDirection: "asc" | "desc";
  filterFieldId: string;
  filterValue: string;
  cursor: string;
  pageSize: number;
  columnIds: string[];
  savedFilterId: string;
};

export type QueryableField = {
  id: string;
  fieldType: string;
  label?: string;
  status?: string;
  configuration?: Record<string, unknown>;
  options?: Array<{ id: string; label: string }>;
};

const UNSORTABLE_QUERY_TYPES = new Set(["option_list", "null_only"]);
const UUID_LITERAL = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const DECIMAL_LITERAL = /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/;
const INTEGER_LITERAL = /^-?(?:0|[1-9][0-9]*)$/;
const DATE_LITERAL = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
const TIME_LITERAL = /^[0-9]{2}:[0-9]{2}(?::[0-9]{2})?$/;
const DATETIME_LITERAL =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})$/;

export function emptyRecordListQuery(): RecordListQueryState {
  return {
    search: "",
    sortFieldId: "",
    sortDirection: "asc",
    filterFieldId: "",
    filterValue: "",
    cursor: "",
    pageSize: DEFAULT_RECORD_PAGE_SIZE,
    columnIds: [],
    savedFilterId: "",
  };
}

export function queryTypeForSchemaField(fieldType: string): string | null {
  try {
    return queryTypeForField(fieldType);
  } catch {
    return null;
  }
}

export function isFilterableField(field: QueryableField): boolean {
  const queryType = queryTypeForSchemaField(field.fieldType);
  return queryType !== null && queryType !== "null_only" && queryType !== "option_list";
}

export function isSortableField(field: QueryableField): boolean {
  const queryType = queryTypeForSchemaField(field.fieldType);
  return queryType !== null && !UNSORTABLE_QUERY_TYPES.has(queryType);
}

export function parseRecordListQuery(params: URLSearchParams): RecordListQueryState {
  const direction = params.get("direction");
  const pageSizeRaw = params.get("pageSize");
  const pageSize = pageSizeRaw ? Number(pageSizeRaw) : DEFAULT_RECORD_PAGE_SIZE;
  const search = (params.get("q") ?? "").trim().slice(0, MAX_RECORD_SEARCH_LENGTH);
  return {
    search,
    sortFieldId: params.get("sort") ?? "",
    sortDirection: direction === "desc" ? "desc" : "asc",
    filterFieldId: params.get("filterField") ?? "",
    filterValue: params.get("filterValue") ?? "",
    cursor: params.get("cursor") ?? "",
    pageSize:
      Number.isInteger(pageSize) && pageSize >= 1 && pageSize <= MAX_RECORD_PAGE_SIZE
        ? pageSize
        : DEFAULT_RECORD_PAGE_SIZE,
    columnIds: parseColumnIds(params.get("columns")),
    savedFilterId: parseSavedFilterId(params.get("savedFilter")),
  };
}

function parseSavedFilterId(raw: string | null): string {
  const value = (raw ?? "").trim();
  return UUID_LITERAL.test(value) ? value : "";
}

function parseColumnIds(raw: string | null): string[] {
  if (!raw) {
    return [];
  }
  const seen = new Set<string>();
  const ids: string[] = [];
  for (const part of raw.split(",")) {
    const id = part.trim();
    if (!id || seen.has(id)) {
      continue;
    }
    seen.add(id);
    ids.push(id);
  }
  return ids;
}

export function serializeRecordListQuery(state: RecordListQueryState): URLSearchParams {
  const params = new URLSearchParams();
  if (state.search) {
    params.set("q", state.search);
  }
  if (state.sortFieldId) {
    params.set("sort", state.sortFieldId);
    params.set("direction", state.sortDirection);
  }
  if (state.filterFieldId && state.filterValue !== "") {
    params.set("filterField", state.filterFieldId);
    params.set("filterValue", state.filterValue);
  }
  if (state.cursor) {
    params.set("cursor", state.cursor);
  }
  if (state.pageSize !== DEFAULT_RECORD_PAGE_SIZE) {
    params.set("pageSize", String(state.pageSize));
  }
  if (state.columnIds.length > 0) {
    params.set("columns", state.columnIds.join(","));
  }
  if (state.savedFilterId) {
    params.set("savedFilter", state.savedFilterId);
  }
  return params;
}

export function recordListHref(pathname: string, state: RecordListQueryState): string {
  const query = serializeRecordListQuery(state).toString();
  return query ? `${pathname}?${query}` : pathname;
}

export function hasRecordListOverrides(state: RecordListQueryState): boolean {
  return Boolean(
    state.search ||
    state.sortFieldId ||
    state.filterFieldId ||
    state.filterValue ||
    state.cursor ||
    state.pageSize !== DEFAULT_RECORD_PAGE_SIZE ||
    state.columnIds.length > 0 ||
    Boolean(state.savedFilterId),
  );
}

export function resolveVisibleColumnIds(availableIds: string[], requestedIds: string[]): string[] {
  if (availableIds.length === 0) {
    return [];
  }
  if (requestedIds.length === 0) {
    return availableIds;
  }
  const allowed = new Set(availableIds);
  const visible = requestedIds.filter((id) => allowed.has(id));
  return visible.length > 0 ? visible : availableIds;
}

export function normalizeColumnIds(availableIds: string[], selectedIds: string[]): string[] {
  const visible = resolveVisibleColumnIds(availableIds, selectedIds);
  if (
    visible.length === availableIds.length &&
    visible.every((id, index) => id === availableIds[index])
  ) {
    return [];
  }
  return visible;
}

export function canonicalizeFilterValue(fieldType: string, rawValue: string): string | null {
  const queryType = queryTypeForSchemaField(fieldType);
  const value = rawValue.trim();
  if (!queryType || value === "") {
    return null;
  }
  if (
    queryType === "text" ||
    queryType === "option" ||
    queryType === "lookup" ||
    queryType === "user"
  ) {
    return value.length <= MAX_RECORD_SEARCH_LENGTH ? value : null;
  }
  if (queryType === "integer") {
    return INTEGER_LITERAL.test(value) ? value : null;
  }
  if (queryType === "decimal" || queryType === "currency" || queryType === "percentage") {
    return DECIMAL_LITERAL.test(value) ? value : null;
  }
  if (queryType === "boolean") {
    return value === "true" || value === "false" ? value : null;
  }
  if (queryType === "date") {
    return DATE_LITERAL.test(value) ? value : null;
  }
  if (queryType === "time") {
    if (!TIME_LITERAL.test(value)) {
      return null;
    }
    return value.length === 5 ? `${value}:00` : value;
  }
  if (queryType === "datetime") {
    return DATETIME_LITERAL.test(value) ? value : null;
  }
  return null;
}

export function equalityFilter(field: QueryableField, rawValue: string): unknown | null {
  const queryType = queryTypeForSchemaField(field.fieldType);
  const canonical = canonicalizeFilterValue(field.fieldType, rawValue);
  if (!queryType || canonical === null) {
    return null;
  }
  let value: unknown = canonical;
  if (queryType === "integer") {
    value = Number(canonical);
  } else if (queryType === "boolean") {
    value = canonical === "true";
  }
  return {
    op: "eq",
    left: { fieldId: field.id },
    right: { type: queryType, value },
  };
}

export function combineQueryFilters(viewFilter: unknown, extraFilter: unknown): unknown {
  if (viewFilter && extraFilter) {
    return { op: "and", args: [viewFilter, extraFilter] };
  }
  return extraFilter ?? viewFilter ?? null;
}

export function resolveQuerySort(
  state: RecordListQueryState,
  viewSort: Array<{ fieldId: string; direction: "asc" | "desc" }>,
  fields: QueryableField[],
): Array<{ fieldId: string; direction: "asc" | "desc" }> {
  const field = fields.find((item) => item.id === state.sortFieldId);
  if (field && isSortableField(field)) {
    return [{ fieldId: field.id, direction: state.sortDirection }];
  }
  return viewSort;
}

export function resolveQueryFilter(
  state: RecordListQueryState,
  viewFilter: unknown,
  fields: QueryableField[],
): { filter: unknown; error: string | null } {
  if (!state.filterFieldId && state.filterValue === "") {
    return { filter: viewFilter ?? null, error: null };
  }
  const field = fields.find((item) => item.id === state.filterFieldId);
  if (!field || !isFilterableField(field)) {
    return { filter: viewFilter ?? null, error: "Choose a readable field to filter." };
  }
  const extra = equalityFilter(field, state.filterValue);
  if (!extra) {
    return { filter: viewFilter ?? null, error: "Enter a valid filter value." };
  }
  return { filter: combineQueryFilters(viewFilter, extra), error: null };
}
