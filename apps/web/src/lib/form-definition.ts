export const FORM_FORMAT_VERSION = 1;
export const FORM_MODES = ["create", "edit", "view"] as const;
export const FORM_NODE_KINDS = ["section", "group", "columns", "field"] as const;
export const MAX_LAYOUT_DEPTH = 8;
export const MAX_LAYOUT_NODES = 200;

const DEFINITION_KEYS = ["entityId", "formId", "formatVersion", "layout", "modes", "name"] as const;

const NODE_KEYS: Record<(typeof FORM_NODE_KINDS)[number], readonly string[]> = {
  section: ["children", "id", "kind", "label"],
  group: ["children", "id", "kind", "label"],
  columns: ["children", "count", "id", "kind"],
  field: ["fieldId", "id", "kind", "span"],
};

export type FormMode = (typeof FORM_MODES)[number];
export type FormNodeKind = (typeof FORM_NODE_KINDS)[number];

export type FormFieldNode = {
  id: string;
  kind: "field";
  fieldId: string;
  span: number;
};

export type FormContainerNode = {
  id: string;
  kind: "section" | "group" | "columns";
  label?: string;
  count?: number;
  children: FormLayoutNode[];
};

export type FormLayoutNode = FormFieldNode | FormContainerNode;

export type FormDefinition = {
  formatVersion: 1;
  formId: string;
  entityId: string;
  name: string;
  modes: FormMode[];
  layout: FormLayoutNode[];
};

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function requireUuid(value: unknown, message: string): string {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    throw new Error(message);
  }
  return value.toLowerCase();
}

function requireLabel(value: unknown): string {
  if (typeof value !== "string") {
    throw new Error("Enter a form label.");
  }
  const label = value.trim();
  if (!label || label.length > 120) {
    throw new Error("Enter a form label of 120 characters or fewer.");
  }
  return label;
}

function parseNode(
  node: unknown,
  depth: number,
  state: { nodes: number; ids: Set<string>; fields: Set<string> },
): FormLayoutNode {
  if (depth > MAX_LAYOUT_DEPTH) {
    throw new Error("Form layout exceeds the maximum depth.");
  }
  if (!node || typeof node !== "object" || Array.isArray(node)) {
    throw new Error("Form layout nodes must be objects.");
  }
  const record = node as Record<string, unknown>;
  const kind = record.kind;
  if (kind !== "section" && kind !== "group" && kind !== "columns" && kind !== "field") {
    throw new Error("Enter a supported layout node kind.");
  }
  const keys = Object.keys(record).sort();
  const expected = [...NODE_KEYS[kind]].sort();
  if (keys.length !== expected.length || keys.some((key, index) => key !== expected[index])) {
    throw new Error("Layout nodes contain unsupported keys.");
  }
  const nodeId = requireUuid(record.id, "Layout node IDs must be UUIDs.");
  if (state.ids.has(nodeId)) {
    throw new Error("Layout node IDs must be unique.");
  }
  state.ids.add(nodeId);
  state.nodes += 1;
  if (state.nodes > MAX_LAYOUT_NODES) {
    throw new Error("Form layout exceeds the maximum node count.");
  }
  if (kind === "field") {
    const fieldId = requireUuid(record.fieldId, "Field IDs must be UUIDs.");
    if (state.fields.has(fieldId)) {
      throw new Error("Each field can appear only once on a form.");
    }
    state.fields.add(fieldId);
    const span = record.span;
    if (typeof span !== "number" || !Number.isInteger(span) || span < 1 || span > 12) {
      throw new Error("Field span must be an integer from 1 to 12.");
    }
    return { id: nodeId, kind: "field", fieldId, span };
  }
  if (!Array.isArray(record.children)) {
    throw new Error("Layout children must be a list.");
  }
  const children = record.children.map((child) => parseNode(child, depth + 1, state));
  if (kind === "columns") {
    const count = record.count;
    if (typeof count !== "number" || !Number.isInteger(count) || count < 1 || count > 4) {
      throw new Error("Column count must be an integer from 1 to 4.");
    }
    return { id: nodeId, kind, count, children };
  }
  return { id: nodeId, kind, label: requireLabel(record.label), children };
}

export function parseFormDefinition(document: unknown): FormDefinition {
  if (!document || typeof document !== "object" || Array.isArray(document)) {
    throw new Error("Form definition must be an object.");
  }
  const record = document as Record<string, unknown>;
  const keys = Object.keys(record).sort();
  if (
    keys.length !== DEFINITION_KEYS.length ||
    keys.some((key, index) => key !== DEFINITION_KEYS[index])
  ) {
    throw new Error("Form definition contains unsupported keys.");
  }
  if (record.formatVersion !== FORM_FORMAT_VERSION) {
    throw new Error("Unsupported form format version.");
  }
  if (!Array.isArray(record.modes) || record.modes.length === 0) {
    throw new Error("Enter at least one form mode.");
  }
  const modes: FormMode[] = [];
  for (const mode of record.modes) {
    if (mode !== "create" && mode !== "edit" && mode !== "view") {
      throw new Error("Enter a supported form mode.");
    }
    if (modes.includes(mode)) {
      throw new Error("Form modes must be unique.");
    }
    modes.push(mode);
  }
  if (!Array.isArray(record.layout)) {
    throw new Error("Form layout must be a list of nodes.");
  }
  return {
    formatVersion: 1,
    formId: requireUuid(record.formId, "Form IDs must be UUIDs."),
    entityId: requireUuid(record.entityId, "Entity IDs must be UUIDs."),
    name: requireLabel(record.name),
    modes,
    layout: parseFormLayout(record.layout),
  };
}

export function parseFormLayout(layout: unknown): FormLayoutNode[] {
  if (!Array.isArray(layout)) {
    throw new Error("Form layout must be a list of nodes.");
  }
  const state = { nodes: 0, ids: new Set<string>(), fields: new Set<string>() };
  return layout.map((node) => parseNode(node, 1, state));
}
