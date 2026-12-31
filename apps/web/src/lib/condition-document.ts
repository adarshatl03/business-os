import {
  conditionTypeForField,
  operatorsForConditionType,
  parseConditionDocument,
  type ConditionDocument,
} from "./condition-ast";
import {
  canonicalFieldId,
  type QueryAstNode,
  type QueryField,
  type QueryLiteralType,
} from "./expression-ast";

export type ConditionEditorField = QueryField & {
  label: string;
  options?: Array<{ id: string; label: string }>;
};

export type ConditionClause = {
  negated: boolean;
  fieldId: string;
  op: string;
  rawValue: string;
};

export type ConditionDraft = {
  combine: "and" | "or";
  clauses: ConditionClause[];
};

const NULL_OPS = new Set(["is_null", "is_missing"]);

export function queryFieldsForEditor(fields: ConditionEditorField[]): QueryField[] {
  return fields.map((field) => ({
    id: field.id,
    type: field.type,
    configuration: field.configuration,
  }));
}

export function defaultClause(field: ConditionEditorField): ConditionClause {
  const operators = operatorsForConditionType(conditionTypeForField(field.type));
  const op = operators.includes("eq")
    ? "eq"
    : operators.includes("is_missing")
      ? "is_missing"
      : operators[0];
  return {
    negated: false,
    fieldId: canonicalFieldId(field.id),
    op,
    rawValue: defaultRawValue(conditionTypeForField(field.type), op, field),
  };
}

function defaultRawValue(queryType: string, op: string, field: ConditionEditorField): string {
  if (op === "is_null" || op === "is_missing") {
    return "";
  }
  if (queryType === "integer") {
    return "0";
  }
  if (queryType === "decimal" || queryType === "currency" || queryType === "percentage") {
    return "0.00";
  }
  if (queryType === "boolean") {
    return "false";
  }
  if (queryType === "date") {
    return "2027-01-15";
  }
  if (queryType === "time") {
    return "09:00:00";
  }
  if (queryType === "datetime") {
    return "2027-01-15T00:00:00Z";
  }
  if (queryType === "option" || queryType === "option_list") {
    return field.options?.[0]?.id ?? "";
  }
  if (queryType === "lookup" || queryType === "user") {
    return field.id;
  }
  return "";
}

export function emptyConditionDraft(fields: ConditionEditorField[]): ConditionDraft {
  const first = fields[0];
  if (!first) {
    throw new Error("A condition needs at least one field.");
  }
  return { combine: "and", clauses: [defaultClause(first)] };
}

export function draftFromDocument(
  document: unknown,
  fields: ConditionEditorField[],
): ConditionDraft | null {
  try {
    const parsed = parseConditionDocument(document, queryFieldsForEditor(fields));
    return flattenExpression(parsed.expression);
  } catch {
    return null;
  }
}

export function documentFromDraft(
  draft: ConditionDraft,
  fields: ConditionEditorField[],
): ConditionDocument {
  if (draft.clauses.length === 0) {
    throw new Error("A condition needs at least one clause.");
  }
  const nodes = draft.clauses.map((clause) => nodeFromClause(clause, fields));
  const expression = nodes.length === 1 ? nodes[0] : { op: draft.combine, args: nodes };
  return parseConditionDocument({ formatVersion: 1, expression }, queryFieldsForEditor(fields));
}

export function validateConditionDocument(
  document: unknown,
  fields: ConditionEditorField[],
): ConditionDocument {
  return parseConditionDocument(document, queryFieldsForEditor(fields));
}

function flattenExpression(node: QueryAstNode): ConditionDraft | null {
  if (node.op === "and" || node.op === "or") {
    const clauses: ConditionClause[] = [];
    for (const child of node.args ?? []) {
      const clause = clauseFromNode(child);
      if (clause === null) {
        return null;
      }
      clauses.push(clause);
    }
    if (clauses.length < 2) {
      return null;
    }
    return { combine: node.op, clauses };
  }
  const clause = clauseFromNode(node);
  return clause === null ? null : { combine: "and", clauses: [clause] };
}

function clauseFromNode(node: QueryAstNode): ConditionClause | null {
  if (node.op === "not") {
    if (!node.args || node.args.length !== 1) {
      return null;
    }
    const inner = clauseFromNode(node.args[0]);
    return inner === null ? null : { ...inner, negated: true };
  }
  if (!node.left?.fieldId) {
    return null;
  }
  return {
    negated: false,
    fieldId: node.left.fieldId,
    op: node.op,
    rawValue: rawValueFromNode(node),
  };
}

function rawValueFromNode(node: QueryAstNode): string {
  if (NULL_OPS.has(node.op) || node.right === undefined) {
    return "";
  }
  if ("fieldId" in node.right) {
    return "";
  }
  const value = node.right.value;
  if (Array.isArray(value)) {
    return value.map((item) => String(item)).join(", ");
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  return value == null ? "" : String(value);
}

function nodeFromClause(clause: ConditionClause, fields: ConditionEditorField[]): QueryAstNode {
  const field = fields.find(
    (item) => canonicalFieldId(item.id) === canonicalFieldId(clause.fieldId),
  );
  if (!field) {
    throw new Error("Condition field IDs must match configured fields.");
  }
  const comparison = comparisonFromClause(clause, field);
  return clause.negated ? { op: "not", args: [comparison] } : comparison;
}

function comparisonFromClause(clause: ConditionClause, field: ConditionEditorField): QueryAstNode {
  const fieldId = canonicalFieldId(field.id);
  const queryType = conditionTypeForField(field.type);
  const operators = operatorsForConditionType(queryType);
  if (!operators.includes(clause.op)) {
    throw new Error("Enter a supported condition operator.");
  }
  if (NULL_OPS.has(clause.op)) {
    return { op: clause.op, left: { fieldId } };
  }
  return {
    op: clause.op,
    left: { fieldId },
    right: {
      type: literalTypeFor(queryType),
      value: parseRawLiteral(queryType, clause.op, clause.rawValue, field),
    },
  };
}

function literalTypeFor(queryType: string): QueryLiteralType {
  if (queryType === "option_list") {
    return "option";
  }
  if (queryType === "null_only") {
    throw new Error("Attachment fields only support is_null and is_missing.");
  }
  return queryType as QueryLiteralType;
}

function parseRawLiteral(
  queryType: string,
  op: string,
  rawValue: string,
  field: ConditionEditorField,
): unknown {
  const trimmed = rawValue.trim();
  if (op === "in") {
    const items = splitList(trimmed);
    if (items.length === 0) {
      throw new Error("in requires a non-empty typed list.");
    }
    return items.map((item) => parseScalarLiteral(queryType, item, field));
  }
  if (queryType === "option_list" && op === "eq") {
    return splitList(trimmed).map((item) => canonicalOptionId(item, field));
  }
  return parseScalarLiteral(queryType, trimmed, field);
}

function parseScalarLiteral(
  queryType: string,
  rawValue: string,
  field: ConditionEditorField,
): unknown {
  if (queryType === "text") {
    return rawValue;
  }
  if (queryType === "integer") {
    if (!/^-?(?:0|[1-9][0-9]*)$/.test(rawValue)) {
      throw new Error("Integer query literals must be JSON integers.");
    }
    return Number(rawValue);
  }
  if (queryType === "decimal" || queryType === "currency" || queryType === "percentage") {
    return rawValue;
  }
  if (queryType === "boolean") {
    if (rawValue === "true") {
      return true;
    }
    if (rawValue === "false") {
      return false;
    }
    throw new Error("Boolean values must be true or false.");
  }
  if (queryType === "option" || queryType === "option_list") {
    return canonicalOptionId(rawValue, field);
  }
  if (queryType === "lookup" || queryType === "user") {
    return canonicalFieldId(rawValue);
  }
  return rawValue;
}

function canonicalOptionId(value: string, field: ConditionEditorField): string {
  const optionId = canonicalFieldId(value);
  const options = field.options ?? [];
  if (options.length > 0 && !options.some((option) => canonicalFieldId(option.id) === optionId)) {
    throw new Error("Choice values must be option UUID strings.");
  }
  return optionId;
}

function splitList(rawValue: string): string[] {
  if (rawValue === "") {
    return [];
  }
  return rawValue
    .split(",")
    .map((item) => item.trim())
    .filter((item) => item !== "");
}
