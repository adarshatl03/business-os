import { parseQueryAst, type QueryAstNode } from "./query-ast";

export const VIEW_FORMAT_VERSION = 1;
export const VIEW_KINDS = ["grid"] as const;
export const VIEW_ACTIONS = ["create", "edit", "view", "delete"] as const;
export const MAX_VIEW_COLUMNS = 40;
export const MAX_VIEW_SORT_FIELDS = 3;

const DEFINITION_KEYS = [
  "actions",
  "columns",
  "entityId",
  "filter",
  "formatVersion",
  "forms",
  "kind",
  "name",
  "sort",
  "viewId",
] as const;
const COLUMN_KEYS = ["fieldId", "label"] as const;
const SORT_KEYS = ["direction", "fieldId"] as const;
const FORM_REF_KEYS = ["create", "edit", "view"] as const;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export type ViewKind = (typeof VIEW_KINDS)[number];
export type ViewAction = (typeof VIEW_ACTIONS)[number];

export type ViewColumn = {
  fieldId: string;
  label: string;
};

export type ViewSort = {
  fieldId: string;
  direction: "asc" | "desc";
};

export type ViewDefinition = {
  formatVersion: 1;
  viewId: string;
  entityId: string;
  name: string;
  kind: ViewKind;
  columns: ViewColumn[];
  sort: ViewSort[];
  filter: QueryAstNode | null;
  actions: ViewAction[];
  forms: Record<(typeof FORM_REF_KEYS)[number], string | null>;
};

function requireUuid(value: unknown, message: string): string {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    throw new Error(message);
  }
  return value.toLowerCase();
}

function requireLabel(value: unknown, allowEmpty = false): string {
  if (typeof value !== "string") {
    throw new Error("Enter a view label.");
  }
  const label = value.trim();
  if (!label) {
    if (allowEmpty) {
      return "";
    }
    throw new Error("Enter a view label of 120 characters or fewer.");
  }
  if (label.length > 120) {
    throw new Error("Enter a view label of 120 characters or fewer.");
  }
  return label;
}

function requireKeys(
  record: Record<string, unknown>,
  expected: readonly string[],
  message: string,
) {
  const keys = Object.keys(record).sort();
  const wanted = [...expected].sort();
  if (keys.length !== wanted.length || keys.some((key, index) => key !== wanted[index])) {
    throw new Error(message);
  }
}

export function parseViewDefinition(document: unknown): ViewDefinition {
  if (!document || typeof document !== "object" || Array.isArray(document)) {
    throw new Error("View definition must be an object.");
  }
  const record = document as Record<string, unknown>;
  requireKeys(record, DEFINITION_KEYS, "View definition contains unsupported keys.");
  if (record.formatVersion !== VIEW_FORMAT_VERSION) {
    throw new Error("Unsupported view format version.");
  }
  if (record.kind !== "grid") {
    throw new Error("Enter a supported view kind.");
  }
  return {
    formatVersion: 1,
    viewId: requireUuid(record.viewId, "View IDs must be UUIDs."),
    entityId: requireUuid(record.entityId, "Entity IDs must be UUIDs."),
    name: requireLabel(record.name),
    kind: "grid",
    columns: parseColumns(record.columns),
    sort: parseSort(record.sort),
    filter: parseFilter(record.filter),
    actions: parseActions(record.actions),
    forms: parseForms(record.forms),
  };
}

function parseColumns(value: unknown): ViewColumn[] {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error("Enter at least one view column.");
  }
  if (value.length > MAX_VIEW_COLUMNS) {
    throw new Error("Views accept at most 40 columns.");
  }
  const columns: ViewColumn[] = [];
  const seen = new Set<string>();
  for (const item of value) {
    if (!item || typeof item !== "object" || Array.isArray(item)) {
      throw new Error("Each column needs fieldId and label.");
    }
    const record = item as Record<string, unknown>;
    requireKeys(record, COLUMN_KEYS, "Each column needs fieldId and label.");
    const fieldId = requireUuid(record.fieldId, "Field IDs must be UUIDs.");
    if (seen.has(fieldId)) {
      throw new Error("Column field IDs must be unique.");
    }
    seen.add(fieldId);
    columns.push({ fieldId, label: requireLabel(record.label, true) });
  }
  return columns;
}

function parseSort(value: unknown): ViewSort[] {
  if (!Array.isArray(value)) {
    throw new Error("Sort must be a list of field directions.");
  }
  if (value.length > MAX_VIEW_SORT_FIELDS) {
    throw new Error("Views accept at most 3 sort fields.");
  }
  const sort: ViewSort[] = [];
  const seen = new Set<string>();
  for (const item of value) {
    if (!item || typeof item !== "object" || Array.isArray(item)) {
      throw new Error("Each sort entry needs fieldId and direction.");
    }
    const record = item as Record<string, unknown>;
    requireKeys(record, SORT_KEYS, "Each sort entry needs fieldId and direction.");
    const fieldId = requireUuid(record.fieldId, "Field IDs must be UUIDs.");
    if (record.direction !== "asc" && record.direction !== "desc") {
      throw new Error("Sort direction must be asc or desc.");
    }
    if (seen.has(fieldId)) {
      throw new Error("Sort field IDs must be unique.");
    }
    seen.add(fieldId);
    sort.push({ fieldId, direction: record.direction });
  }
  return sort;
}

function parseFilter(value: unknown): QueryAstNode | null {
  if (value === null) {
    return null;
  }
  try {
    return parseQueryAst(value);
  } catch {
    throw new Error("View filters must use the query language.");
  }
}

function parseActions(value: unknown): ViewAction[] {
  if (!Array.isArray(value)) {
    throw new Error("View actions must be a list.");
  }
  const actions: ViewAction[] = [];
  for (const item of value) {
    if (item !== "create" && item !== "edit" && item !== "view" && item !== "delete") {
      throw new Error("Enter a supported view action.");
    }
    if (actions.includes(item)) {
      throw new Error("View actions must be unique.");
    }
    actions.push(item);
  }
  return actions;
}

function parseForms(value: unknown): ViewDefinition["forms"] {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("View form references must be an object.");
  }
  const record = value as Record<string, unknown>;
  requireKeys(record, FORM_REF_KEYS, "View form references contain unsupported keys.");
  return {
    create: record.create === null ? null : requireUuid(record.create, "Form IDs must be UUIDs."),
    edit: record.edit === null ? null : requireUuid(record.edit, "Form IDs must be UUIDs."),
    view: record.view === null ? null : requireUuid(record.view, "Form IDs must be UUIDs."),
  };
}
