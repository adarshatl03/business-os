import { evaluateConditionDocument } from "@/lib/condition-ast";
import type { FormLayoutNode } from "@/lib/form-definition";
import type { QueryField } from "@/lib/expression-ast";

export const RUNTIME_RULE_KINDS = [
  "visibleWhen",
  "requiredWhen",
  "readOnlyWhen",
  "constraint",
] as const;
export const MAX_RULE_EVALUATIONS = 2000;
export const RECURSIVE_RULE_ERROR = "Field rules cannot contain recursive references.";
export const RULE_EVAL_ERROR = "A field rule could not be evaluated.";

export type RuntimeRuleKind = (typeof RUNTIME_RULE_KINDS)[number];

export type RuntimeFieldRule = {
  kind: RuntimeRuleKind;
  condition: unknown;
  message?: string;
};

export type RuntimeRuleField = {
  id: string;
  fieldType: string;
  required?: boolean;
  readOnly?: boolean;
  validation?: unknown;
};

export type EvaluatedRuntimeField<T extends RuntimeRuleField> = T & {
  visible: boolean;
  required: boolean;
  readOnly: boolean;
  constraintError: string | null;
};

class RuleEvalBudget {
  remaining = MAX_RULE_EVALUATIONS;

  consume(): void {
    this.remaining -= 1;
    if (this.remaining < 0) {
      throw new Error("Condition evaluation exceeded the execution cap.");
    }
  }
}

function isRuntimeRule(rule: unknown): rule is RuntimeFieldRule {
  if (typeof rule !== "object" || rule === null || Array.isArray(rule)) {
    return false;
  }
  const kind = (rule as { kind?: unknown }).kind;
  return RUNTIME_RULE_KINDS.includes(kind as RuntimeRuleKind);
}

export function runtimeFieldRules(field: RuntimeRuleField): RuntimeFieldRule[] {
  if (!Array.isArray(field.validation)) {
    return [];
  }
  return field.validation.filter(isRuntimeRule);
}

function nodeFieldIds(node: unknown): string[] {
  if (typeof node !== "object" || node === null || Array.isArray(node)) {
    return [];
  }
  const value = node as Record<string, unknown>;
  const ids: string[] = [];
  for (const side of ["left", "right"]) {
    const operand = value[side];
    if (typeof operand === "object" && operand !== null && "fieldId" in operand) {
      const fieldId = (operand as { fieldId?: unknown }).fieldId;
      if (typeof fieldId === "string") {
        ids.push(fieldId);
      }
    }
  }
  if (Array.isArray(value.args)) {
    for (const child of value.args) {
      ids.push(...nodeFieldIds(child));
    }
  }
  return ids;
}

export function conditionFieldIds(document: unknown): string[] {
  if (typeof document !== "object" || document === null || Array.isArray(document)) {
    return [];
  }
  const value = document as Record<string, unknown>;
  return nodeFieldIds(value.expression ?? document);
}

export function assertFormRuleGraph(fields: RuntimeRuleField[]): void {
  const known = new Set(fields.map((field) => field.id));
  const graph = new Map<string, Set<string>>();
  for (const field of fields) {
    const dependencies = new Set<string>();
    for (const rule of runtimeFieldRules(field)) {
      if (rule.kind !== "visibleWhen") {
        continue;
      }
      for (const dependency of conditionFieldIds(rule.condition)) {
        if (dependency !== field.id && known.has(dependency)) {
          dependencies.add(dependency);
        }
      }
    }
    graph.set(field.id, dependencies);
  }
  const visiting = new Set<string>();
  const visited = new Set<string>();
  const walk = (fieldId: string) => {
    if (visited.has(fieldId)) {
      return;
    }
    if (visiting.has(fieldId)) {
      throw new Error(RECURSIVE_RULE_ERROR);
    }
    visiting.add(fieldId);
    for (const dependency of graph.get(fieldId) ?? []) {
      walk(dependency);
    }
    visiting.delete(fieldId);
    visited.add(fieldId);
  };
  for (const fieldId of graph.keys()) {
    walk(fieldId);
  }
}

function catalogFor(fields: RuntimeRuleField[]): QueryField[] {
  return fields.map((field) => ({
    id: field.id,
    type: field.fieldType,
  }));
}

function evaluateRule(
  rule: RuntimeFieldRule,
  payload: Record<string, unknown>,
  catalog: QueryField[],
  budget: RuleEvalBudget,
): boolean {
  budget.consume();
  return evaluateConditionDocument(rule.condition, payload, catalog);
}

export function evaluateRuntimeFields<T extends RuntimeRuleField>(
  fields: T[],
  payload: Record<string, unknown>,
  options: { view?: boolean } = {},
): EvaluatedRuntimeField<T>[] {
  assertFormRuleGraph(fields);
  const catalog = catalogFor(fields);
  const budget = new RuleEvalBudget();
  return fields.map((field) => {
    const rules = runtimeFieldRules(field);
    let visible = true;
    try {
      for (const rule of rules) {
        if (rule.kind !== "visibleWhen") {
          continue;
        }
        if (!evaluateRule(rule, payload, catalog, budget)) {
          visible = false;
          break;
        }
      }
    } catch {
      return {
        ...field,
        visible: false,
        required: false,
        readOnly: true,
        constraintError: null,
      };
    }
    if (!visible) {
      return {
        ...field,
        visible: false,
        required: false,
        readOnly: true,
        constraintError: null,
      };
    }
    let required = Boolean(field.required);
    let readOnly = Boolean(options.view || field.readOnly);
    let constraintError: string | null = null;
    try {
      for (const rule of rules) {
        if (rule.kind === "visibleWhen") {
          continue;
        }
        const matched = evaluateRule(rule, payload, catalog, budget);
        if (rule.kind === "requiredWhen" && matched) {
          required = true;
        } else if (rule.kind === "readOnlyWhen" && matched) {
          readOnly = true;
        } else if (rule.kind === "constraint" && !matched) {
          constraintError =
            rule.message?.trim() || "This value does not satisfy a field constraint.";
        }
      }
    } catch {
      return {
        ...field,
        visible: true,
        required,
        readOnly: true,
        constraintError: RULE_EVAL_ERROR,
      };
    }
    return {
      ...field,
      visible: true,
      required,
      readOnly,
      constraintError,
    };
  });
}

export function filterLayoutByVisibleFields(
  nodes: FormLayoutNode[],
  visible: Set<string>,
): FormLayoutNode[] {
  const filtered: FormLayoutNode[] = [];
  for (const node of nodes) {
    if (node.kind === "field") {
      if (visible.has(node.fieldId)) {
        filtered.push(node);
      }
      continue;
    }
    filtered.push({
      ...node,
      children: filterLayoutByVisibleFields(node.children, visible),
    });
  }
  return filtered;
}
