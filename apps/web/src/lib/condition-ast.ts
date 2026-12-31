import {
  evaluateQueryAst,
  operatorsForQueryType,
  parseQueryAst,
  queryTypeForField,
  type QueryAstNode,
  type QueryField,
} from "./expression-ast";

export const CONDITION_FORMAT_VERSION = 1;

export type ConditionDocument = {
  formatVersion: number;
  expression: QueryAstNode;
};

function rewriteConditionMessage(message: string): string {
  return message.replaceAll("Query ", "Condition ").replaceAll("query ", "condition ");
}

function conditionError(error: unknown): Error {
  const message = error instanceof Error ? error.message : "Invalid condition.";
  return new Error(rewriteConditionMessage(message));
}

export function conditionTypeForField(fieldType: string): string {
  try {
    return queryTypeForField(fieldType);
  } catch (error) {
    throw conditionError(error);
  }
}

export function operatorsForConditionType(queryType: string): string[] {
  return operatorsForQueryType(queryType);
}

export function parseConditionAst(node: unknown, fields?: QueryField[]): QueryAstNode {
  try {
    return parseQueryAst(node, fields);
  } catch (error) {
    throw conditionError(error);
  }
}

export function parseConditionDocument(
  document: unknown,
  fields?: QueryField[],
): ConditionDocument {
  if (typeof document !== "object" || document === null || Array.isArray(document)) {
    throw new Error("Condition documents must be objects.");
  }
  const value = document as Record<string, unknown>;
  const extra = Object.keys(value).filter((key) => key !== "formatVersion" && key !== "expression");
  if (extra.length > 0) {
    throw new Error("Condition documents reject unknown keys.");
  }
  if (value.formatVersion !== CONDITION_FORMAT_VERSION) {
    throw new Error("Condition documents require formatVersion 1.");
  }
  if (!("expression" in value)) {
    throw new Error("Condition documents require an expression.");
  }
  return {
    formatVersion: CONDITION_FORMAT_VERSION,
    expression: parseConditionAst(value.expression, fields),
  };
}

export function evaluateConditionAst(
  node: unknown,
  payload: Record<string, unknown>,
  fields: QueryField[],
): boolean {
  try {
    return evaluateQueryAst(node, payload, fields);
  } catch (error) {
    throw conditionError(error);
  }
}

export function evaluateConditionDocument(
  document: unknown,
  payload: Record<string, unknown>,
  fields: QueryField[],
): boolean {
  const parsed = parseConditionDocument(document, fields);
  return evaluateConditionAst(parsed.expression, payload, fields);
}

/** Constrained UI preview. The backend remains authoritative. */
export function previewConditionDocument(
  document: unknown,
  payload: Record<string, unknown>,
  fields: QueryField[],
): boolean {
  return evaluateConditionDocument(document, payload, fields);
}
