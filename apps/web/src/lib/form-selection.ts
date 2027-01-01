import { FORM_MODES, type FormMode } from "@/lib/form-definition";

export const FORM_SELECTION_FORMAT_VERSION = 1;
const SELECTION_KEYS = ["actions", "formatVersion", "views"] as const;
const ACTION_KEYS = [...FORM_MODES].sort();
const VIEW_KEYS = ["formId", "viewId"] as const;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const MAX_VIEW_BINDINGS = 50;

export type FormSelection = {
  formatVersion: 1;
  actions: Record<FormMode, string | null>;
  views: Array<{ viewId: string; formId: string }>;
};

function requireUuid(value: unknown, message: string): string {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    throw new Error(message);
  }
  return value.toLowerCase();
}

export function emptyFormSelection(): FormSelection {
  return {
    formatVersion: 1,
    actions: { create: null, edit: null, view: null },
    views: [],
  };
}

export function parseFormSelection(document: unknown): FormSelection {
  if (!document || typeof document !== "object" || Array.isArray(document)) {
    throw new Error("Form selection must be an object.");
  }
  const record = document as Record<string, unknown>;
  const keys = Object.keys(record).sort();
  if (
    keys.length !== SELECTION_KEYS.length ||
    keys.some((key, index) => key !== SELECTION_KEYS[index])
  ) {
    throw new Error("Form selection contains unsupported keys.");
  }
  if (record.formatVersion !== FORM_SELECTION_FORMAT_VERSION) {
    throw new Error("Unsupported form selection format version.");
  }
  if (!record.actions || typeof record.actions !== "object" || Array.isArray(record.actions)) {
    throw new Error("Form actions must be an object.");
  }
  const actions = record.actions as Record<string, unknown>;
  const actionKeys = Object.keys(actions).sort();
  if (
    actionKeys.length !== ACTION_KEYS.length ||
    actionKeys.some((key, index) => key !== ACTION_KEYS[index])
  ) {
    throw new Error("Form actions must include create, edit and view.");
  }
  const parsedActions = { create: null, edit: null, view: null } as Record<FormMode, string | null>;
  for (const mode of FORM_MODES) {
    const value = actions[mode];
    parsedActions[mode] =
      value === null ? null : requireUuid(value, "Selected form IDs must be UUIDs.");
  }
  if (!Array.isArray(record.views)) {
    throw new Error("Form view bindings must be a list.");
  }
  if (record.views.length > MAX_VIEW_BINDINGS) {
    throw new Error("Form view bindings exceed the allowed count.");
  }
  const seen = new Set<string>();
  const views = record.views.map((entry) => {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
      throw new Error("Form view bindings are invalid.");
    }
    const view = entry as Record<string, unknown>;
    const viewKeys = Object.keys(view).sort();
    if (
      viewKeys.length !== VIEW_KEYS.length ||
      viewKeys.some((key, index) => key !== VIEW_KEYS[index])
    ) {
      throw new Error("Form view bindings are invalid.");
    }
    const viewId = requireUuid(view.viewId, "View IDs must be UUIDs.");
    if (seen.has(viewId)) {
      throw new Error("Form view bindings must use unique view IDs.");
    }
    seen.add(viewId);
    return {
      viewId,
      formId: requireUuid(view.formId, "Selected form IDs must be UUIDs."),
    };
  });
  return {
    formatVersion: 1,
    actions: parsedActions,
    views,
  };
}
