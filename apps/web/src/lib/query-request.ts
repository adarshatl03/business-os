import {
  canonicalFieldId,
  parseQueryAst,
  queryTypeForField,
  type QueryAstNode,
  type QueryField,
} from "./query-ast";

export type QueryRequestField = QueryField & {
  status?: string;
  optionIds?: string[];
};

export type QueryRequest = {
  filter: QueryAstNode | null;
  search: string | null;
  sort: Array<{ fieldId: string; direction: "asc" | "desc" }>;
  select: string[] | null;
  pageSize: number;
  cursor: string | null;
  relationshipDepth: number;
};

const REQUEST_KEYS = new Set([
  "filter",
  "search",
  "sort",
  "select",
  "pageSize",
  "cursor",
  "relationshipDepth",
]);
const DEFAULT_PAGE_SIZE = 50;
const MAX_PAGE_SIZE = 100;
const MAX_SORT_FIELDS = 3;
const MAX_IN_VALUES = 50;
const MAX_FILTER_TEXT = 200;
const MAX_RELATIONSHIP_DEPTH = 1;
const UNSORTABLE_QUERY_TYPES = new Set(["option_list", "null_only"]);

type CatalogField = QueryRequestField & {
  id: string;
  queryType: string;
  optionIds: string[];
};

export function validateQueryRequest(request: unknown, fields: QueryRequestField[]): QueryRequest {
  if (!isObject(request)) {
    throw new Error("Query requests must be objects.");
  }
  if (Object.keys(request).some((key) => !REQUEST_KEYS.has(key))) {
    throw new Error("Query requests reject unknown keys.");
  }
  const catalog = queryCatalog(fields);
  const canonical: QueryRequest = {
    filter: null,
    search: null,
    sort: [],
    select: null,
    pageSize: DEFAULT_PAGE_SIZE,
    cursor: null,
    relationshipDepth: 0,
  };
  if ("search" in request) {
    canonical.search = validateSearch(request.search);
  }
  if ("filter" in request && request.filter !== null) {
    const parsed = parseQueryAst(request.filter, [...catalog.values()]);
    validateFilterValues(parsed, catalog);
    canonical.filter = parsed;
  }
  if ("sort" in request) {
    canonical.sort = validateSort(request.sort, catalog);
  }
  if ("select" in request) {
    canonical.select = validateSelect(request.select, catalog);
  }
  if ("pageSize" in request) {
    canonical.pageSize = validatePageSize(request.pageSize);
  }
  if ("cursor" in request) {
    canonical.cursor = validateCursor(request.cursor);
  }
  if ("relationshipDepth" in request) {
    canonical.relationshipDepth = validateRelationshipDepth(request.relationshipDepth);
  }
  return canonical;
}

function queryCatalog(fields: QueryRequestField[]): Map<string, CatalogField> {
  const catalog = new Map<string, CatalogField>();
  for (const field of fields) {
    if (field.status === "archived") {
      continue;
    }
    const id = canonicalFieldId(field.id);
    catalog.set(id, {
      ...field,
      id,
      queryType: queryTypeForField(field.type),
      optionIds: (field.optionIds ?? []).map((optionId) => optionId.toLowerCase()),
    });
  }
  return catalog;
}

function validateSort(
  value: unknown,
  catalog: Map<string, CatalogField>,
): Array<{ fieldId: string; direction: "asc" | "desc" }> {
  if (!Array.isArray(value)) {
    throw new Error("Sort must be a list of field directions.");
  }
  if (value.length > MAX_SORT_FIELDS) {
    throw new Error("Queries accept at most 3 sort fields.");
  }
  const canonical: Array<{ fieldId: string; direction: "asc" | "desc" }> = [];
  const seen = new Set<string>();
  for (const item of value) {
    if (!isObject(item) || Object.keys(item).sort().join(",") !== "direction,fieldId") {
      throw new Error("Each sort entry needs fieldId and direction.");
    }
    const fieldId = requireQueryField(item.fieldId, catalog);
    if (item.direction !== "asc" && item.direction !== "desc") {
      throw new Error("Sort direction must be asc or desc.");
    }
    if (UNSORTABLE_QUERY_TYPES.has(catalog.get(fieldId)?.queryType ?? "")) {
      throw new Error("That field type cannot be used as a sort key.");
    }
    if (seen.has(fieldId)) {
      throw new Error("Sort field IDs must be unique.");
    }
    seen.add(fieldId);
    canonical.push({ fieldId, direction: item.direction });
  }
  return canonical;
}

function validateSelect(value: unknown, catalog: Map<string, CatalogField>): string[] {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error("Select must be a non-empty list of field IDs.");
  }
  const canonical: string[] = [];
  const seen = new Set<string>();
  for (const item of value) {
    const fieldId = requireQueryField(item, catalog);
    if (seen.has(fieldId)) {
      throw new Error("Select field IDs must be unique.");
    }
    seen.add(fieldId);
    canonical.push(fieldId);
  }
  return canonical;
}

function validatePageSize(value: unknown): number {
  if (typeof value !== "number" || !Number.isInteger(value)) {
    throw new Error("pageSize must be a JSON integer.");
  }
  if (value < 1 || value > MAX_PAGE_SIZE) {
    throw new Error("pageSize must be between 1 and 100.");
  }
  return value;
}

function validateSearch(value: unknown): string | null {
  if (value === null) {
    return null;
  }
  if (typeof value !== "string") {
    throw new Error("search must be a string.");
  }
  if (value === "") {
    return null;
  }
  if (value.length > MAX_FILTER_TEXT) {
    throw new Error("search accepts at most 200 characters.");
  }
  return value;
}

function validateCursor(value: unknown): string | null {
  if (value === null) {
    return null;
  }
  if (typeof value !== "string" || value.length === 0) {
    throw new Error("cursor must be null or a non-empty string.");
  }
  return value;
}

function validateRelationshipDepth(value: unknown): number {
  if (typeof value !== "number" || !Number.isInteger(value)) {
    throw new Error("relationshipDepth must be a JSON integer.");
  }
  if (value < 0 || value > MAX_RELATIONSHIP_DEPTH) {
    throw new Error("relationshipDepth must be 0 or 1.");
  }
  return value;
}

function requireQueryField(value: unknown, catalog: Map<string, CatalogField>): string {
  if (typeof value !== "string") {
    throw new Error("Record keys must be field UUID strings.");
  }
  const fieldId = canonicalFieldId(value);
  if (!catalog.has(fieldId)) {
    throw new Error("Query field IDs must match configured fields.");
  }
  return fieldId;
}

function validateFilterValues(node: QueryAstNode, catalog: Map<string, CatalogField>): void {
  if (node.op === "and" || node.op === "or" || node.op === "not") {
    for (const child of node.args ?? []) {
      validateFilterValues(child, catalog);
    }
    return;
  }
  const field = catalog.get(node.left?.fieldId ?? "");
  if (!field || node.op === "is_null" || node.op === "is_missing") {
    return;
  }
  const right = node.right;
  if (!right || "fieldId" in right) {
    return;
  }
  validateLiteralAgainstField(node.op, right.value, field);
}

function validateLiteralAgainstField(op: string, value: unknown, field: CatalogField): void {
  if (op === "in") {
    if (!Array.isArray(value) || value.length > MAX_IN_VALUES) {
      throw new Error("in lists accept at most 50 values.");
    }
    for (const item of value) {
      validateSingleFilterValue(item, field);
    }
    return;
  }
  validateSingleFilterValue(value, field);
}

function validateSingleFilterValue(value: unknown, field: CatalogField): void {
  if (field.queryType === "text") {
    if (typeof value !== "string" || value.length > MAX_FILTER_TEXT) {
      throw new Error("Text filter values accept at most 200 characters.");
    }
    return;
  }
  if (field.queryType === "option" && field.optionIds.length > 0) {
    if (typeof value !== "string" || !field.optionIds.includes(value)) {
      throw new Error("Option filter values must match configured options.");
    }
    return;
  }
  if (field.queryType === "option_list" && field.optionIds.length > 0) {
    const values = Array.isArray(value) ? value : [value];
    if (values.some((item) => typeof item !== "string" || !field.optionIds.includes(item))) {
      throw new Error("Option filter values must match configured options.");
    }
  }
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
