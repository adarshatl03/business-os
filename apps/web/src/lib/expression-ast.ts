export type QueryLiteralType =
  | "text"
  | "integer"
  | "decimal"
  | "currency"
  | "percentage"
  | "date"
  | "time"
  | "datetime"
  | "boolean"
  | "option"
  | "lookup"
  | "user";

export type QueryField = {
  id: string;
  type: string;
  configuration?: Record<string, unknown>;
};

export type QueryAstNode = {
  op: string;
  args?: QueryAstNode[];
  left?: { fieldId: string };
  right?: { fieldId: string } | { type: QueryLiteralType; value: unknown };
};

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const DECIMAL_LITERAL = /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/;
const DATE_LITERAL = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
const TIME_LITERAL = /^[0-9]{2}:[0-9]{2}:[0-9]{2}$/;
const DATETIME_LITERAL =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})$/;
const SAFE_INTEGER_MIN = -(2 ** 53 - 1);
const SAFE_INTEGER_MAX = 2 ** 53 - 1;
const PARSE_DEPTH_GUARD = 32;
const MAX_QUERY_DEPTH = 10;
const MAX_QUERY_NODES = 100;
const MAX_IN_VALUES = 50;
const MAX_EVAL_STEPS = 100;

const BOOLEAN_OPS = new Set(["and", "or", "not"]);
const COMPARE_OPS = new Set(["eq", "ne"]);
const RANGE_OPS = new Set(["gt", "gte", "lt", "lte"]);
const NULL_OPS = new Set(["is_null", "is_missing"]);
const ALLOWLISTED_OPS = new Set([
  "and",
  "or",
  "not",
  "eq",
  "ne",
  "gt",
  "gte",
  "lt",
  "lte",
  "in",
  "contains",
  "is_null",
  "is_missing",
]);
const LITERAL_TYPES = new Set<QueryLiteralType>([
  "text",
  "integer",
  "decimal",
  "currency",
  "percentage",
  "date",
  "time",
  "datetime",
  "boolean",
  "option",
  "lookup",
  "user",
]);
const RANGE_LITERAL_TYPES = new Set<QueryLiteralType>([
  "integer",
  "decimal",
  "currency",
  "percentage",
  "date",
  "time",
  "datetime",
]);
const NODE_KEYS: Record<string, Set<string>> = {
  and: new Set(["op", "args"]),
  or: new Set(["op", "args"]),
  not: new Set(["op", "args"]),
  eq: new Set(["op", "left", "right"]),
  ne: new Set(["op", "left", "right"]),
  gt: new Set(["op", "left", "right"]),
  gte: new Set(["op", "left", "right"]),
  lt: new Set(["op", "left", "right"]),
  lte: new Set(["op", "left", "right"]),
  in: new Set(["op", "left", "right"]),
  contains: new Set(["op", "left", "right"]),
  is_null: new Set(["op", "left"]),
  is_missing: new Set(["op", "left"]),
};
const FIELD_QUERY_TYPES: Record<string, string> = {
  text: "text",
  multiline: "text",
  email: "text",
  url: "text",
  phone: "text",
  auto_number: "text",
  workflow_status: "text",
  integer: "integer",
  decimal: "decimal",
  currency: "currency",
  percentage: "percentage",
  date: "date",
  time: "time",
  datetime: "datetime",
  created_at: "datetime",
  updated_at: "datetime",
  dropdown: "option",
  radio: "option",
  boolean: "boolean",
  user: "user",
  created_by: "user",
  updated_by: "user",
  lookup: "lookup",
  record_id: "lookup",
  checkbox_group: "option_list",
  multi_select: "option_list",
  attachment: "null_only",
};

type CatalogField = {
  id: string;
  type: string;
  queryType: string;
  configuration: Record<string, unknown>;
};

export function canonicalFieldId(value: string): string {
  if (!UUID_PATTERN.test(value)) {
    throw new Error("Record keys must be field UUID strings.");
  }
  return value.toLowerCase();
}

export function queryTypeForField(fieldType: string): string {
  const queryType = FIELD_QUERY_TYPES[fieldType];
  if (!queryType) {
    throw new Error("Enter a supported field type.");
  }
  return queryType;
}

export function operatorsForQueryType(queryType: string): string[] {
  if (queryType === "null_only") {
    return ["is_missing", "is_null"];
  }
  const operators = new Set(["eq", "in", "is_missing", "is_null", "ne"]);
  if (RANGE_LITERAL_TYPES.has(queryType as QueryLiteralType)) {
    operators.add("gt");
    operators.add("gte");
    operators.add("lt");
    operators.add("lte");
  }
  if (queryType === "text" || queryType === "option_list") {
    operators.add("contains");
  }
  return [...operators].sort();
}

export function parseQueryAst(node: unknown, fields?: QueryField[]): QueryAstNode {
  const parsed = parseExpression(node, fieldCatalog(fields), 1);
  if (nodeCount(parsed) > MAX_QUERY_NODES) {
    throw new Error("Query exceeds the maximum node count.");
  }
  return parsed;
}

export function evaluateQueryAst(
  node: unknown,
  payload: Record<string, unknown>,
  fields: QueryField[],
): boolean {
  const catalog = fieldCatalog(fields);
  if (!catalog) {
    throw new Error("Query evaluation requires field metadata.");
  }
  return evaluate(parseQueryAst(node, fields), payload, catalog, { count: 0 });
}

function fieldCatalog(fields?: QueryField[]): Map<string, CatalogField> | null {
  if (!fields) {
    return null;
  }
  const catalog = new Map<string, CatalogField>();
  for (const field of fields) {
    const id = canonicalFieldId(field.id);
    catalog.set(id, {
      id,
      type: field.type,
      queryType: queryTypeForField(field.type),
      configuration: field.configuration ?? {},
    });
  }
  return catalog;
}

function parseExpression(
  node: unknown,
  catalog: Map<string, CatalogField> | null,
  depth: number,
): QueryAstNode {
  if (depth > PARSE_DEPTH_GUARD) {
    throw new Error("Query nesting exceeds the parser safety bound.");
  }
  if (depth > MAX_QUERY_DEPTH) {
    throw new Error("Query nesting exceeds the maximum depth.");
  }
  if (!isObject(node)) {
    throw new Error("Query expressions must be objects.");
  }
  const op = node.op;
  if (typeof op !== "string" || !ALLOWLISTED_OPS.has(op)) {
    throw new Error("Enter an allowlisted query operator.");
  }
  const allowedKeys = NODE_KEYS[op];
  if ([...Object.keys(node)].some((key) => !allowedKeys.has(key))) {
    throw new Error("Query expressions reject unknown keys.");
  }
  if (op === "and" || op === "or") {
    const args = node.args;
    if (!Array.isArray(args) || args.length < 2) {
      throw new Error(`${op} requires two or more nested expressions.`);
    }
    return {
      op,
      args: args.map((child) => parseExpression(child, catalog, depth + 1)),
    };
  }
  if (op === "not") {
    const args = node.args;
    if (!Array.isArray(args) || args.length !== 1) {
      throw new Error("not requires exactly one nested expression.");
    }
    return { op, args: [parseExpression(args[0], catalog, depth + 1)] };
  }
  const left = parseFieldRef(node.left, catalog);
  assertOperatorAllowed(op, left, catalog);
  if (NULL_OPS.has(op)) {
    return { op, left };
  }
  if (COMPARE_OPS.has(op) && isFieldRef(node.right)) {
    const right = parseFieldRef(node.right, catalog);
    assertCompatibleFields(left, right, catalog);
    return { op, left, right };
  }
  return { op, left, right: parseLiteral(node.right, op, left, catalog) };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isFieldRef(value: unknown): value is { fieldId: string } {
  return isObject(value) && Object.keys(value).length === 1 && typeof value.fieldId === "string";
}

function parseFieldRef(
  value: unknown,
  catalog: Map<string, CatalogField> | null,
): { fieldId: string } {
  if (!isFieldRef(value) || Object.keys(value).some((key) => key !== "fieldId")) {
    throw new Error("Field references must use fieldId only.");
  }
  const fieldId = canonicalFieldId(value.fieldId);
  if (catalog && !catalog.has(fieldId)) {
    throw new Error("Query field IDs must match configured fields.");
  }
  return { fieldId };
}

function assertOperatorAllowed(
  op: string,
  left: { fieldId: string },
  catalog: Map<string, CatalogField> | null,
): void {
  if (!catalog) {
    return;
  }
  const queryType = catalog.get(left.fieldId)?.queryType ?? "";
  if (!operatorsForQueryType(queryType).includes(op) && !BOOLEAN_OPS.has(op)) {
    throw new Error("That operator is not allowed for this field type.");
  }
}

function assertCompatibleFields(
  left: { fieldId: string },
  right: { fieldId: string },
  catalog: Map<string, CatalogField> | null,
): void {
  if (!catalog) {
    return;
  }
  const leftType = catalog.get(left.fieldId)?.queryType;
  const rightType = catalog.get(right.fieldId)?.queryType;
  if (leftType !== rightType || leftType === "null_only") {
    throw new Error("Field comparisons require compatible types.");
  }
}

function parseLiteral(
  value: unknown,
  op: string,
  left: { fieldId: string },
  catalog: Map<string, CatalogField> | null,
): { type: QueryLiteralType; value: unknown } {
  if (!isObject(value) || Object.keys(value).sort().join(",") !== "type,value") {
    throw new Error("Query literals must declare type and value.");
  }
  if (typeof value.type !== "string" || !LITERAL_TYPES.has(value.type as QueryLiteralType)) {
    throw new Error("Enter a supported query literal type.");
  }
  const literalType = value.type as QueryLiteralType;
  const expected = expectedLiteralType(op, left, catalog, literalType);
  const queryType = catalog?.get(left.fieldId)?.queryType;
  const configuration = catalog?.get(left.fieldId)?.configuration ?? {};
  return {
    type: expected,
    value: canonicalLiteralValue(expected, value.value, op, queryType, configuration),
  };
}

function expectedLiteralType(
  op: string,
  left: { fieldId: string },
  catalog: Map<string, CatalogField> | null,
  literalType: QueryLiteralType,
): QueryLiteralType {
  if (!catalog) {
    if (RANGE_OPS.has(op) && !RANGE_LITERAL_TYPES.has(literalType)) {
      throw new Error("Range operators require an ordered literal type.");
    }
    if (op === "contains" && literalType !== "text" && literalType !== "option") {
      throw new Error("contains requires a text substring or option UUID.");
    }
    return literalType;
  }
  const queryType = catalog.get(left.fieldId)?.queryType;
  const expected = queryType === "option_list" ? "option" : queryType;
  if (!expected || expected === "null_only" || literalType !== expected) {
    throw new Error("Query literals must match the field type.");
  }
  return expected as QueryLiteralType;
}

function canonicalLiteralValue(
  literalType: QueryLiteralType,
  rawValue: unknown,
  op: string,
  queryType: string | undefined,
  configuration: Record<string, unknown>,
): unknown {
  if (op === "in") {
    if (!Array.isArray(rawValue) || rawValue.length === 0) {
      throw new Error("in requires a non-empty typed list.");
    }
    if (rawValue.length > MAX_IN_VALUES) {
      throw new Error("in lists accept at most 50 values.");
    }
    if (
      queryType === "option_list" ||
      (queryType === undefined && literalType === "option" && Array.isArray(rawValue[0]))
    ) {
      return rawValue.map((item) => canonicalOptionList(item));
    }
    return rawValue.map((item) => canonicalScalar(literalType, item, queryType, configuration));
  }
  if (op === "contains" && (queryType === "option_list" || literalType === "option")) {
    return canonicalUuid(rawValue, "Choice values must be option UUID strings.");
  }
  if (queryType === "option_list") {
    return canonicalOptionList(rawValue);
  }
  if (literalType === "option" && Array.isArray(rawValue)) {
    return canonicalOptionList(rawValue);
  }
  return canonicalScalar(literalType, rawValue, queryType, configuration);
}

function canonicalOptionList(rawValue: unknown): string[] {
  if (!Array.isArray(rawValue)) {
    throw new Error("Multi-select equality requires option UUID lists.");
  }
  const canonical: string[] = [];
  const seen = new Set<string>();
  for (const item of rawValue) {
    const optionId = canonicalUuid(item, "Choice values must be option UUID strings.");
    if (seen.has(optionId)) {
      throw new Error("Option lists cannot repeat IDs.");
    }
    seen.add(optionId);
    canonical.push(optionId);
  }
  return canonical;
}

function canonicalScalar(
  literalType: QueryLiteralType,
  rawValue: unknown,
  queryType: string | undefined,
  configuration: Record<string, unknown>,
): unknown {
  if (literalType === "text") {
    if (typeof rawValue !== "string") {
      throw new Error("Text query literals must be strings.");
    }
    return rawValue;
  }
  if (literalType === "integer") {
    if (typeof rawValue !== "number" || !Number.isInteger(rawValue)) {
      throw new Error("Integer query literals must be JSON integers.");
    }
    if (rawValue < SAFE_INTEGER_MIN || rawValue > SAFE_INTEGER_MAX) {
      throw new Error("Integer query literals are outside the safe range.");
    }
    return rawValue;
  }
  if (literalType === "decimal" || literalType === "currency" || literalType === "percentage") {
    return canonicalDecimal(rawValue, configuration, queryType);
  }
  if (literalType === "date") {
    if (typeof rawValue !== "string" || !DATE_LITERAL.test(rawValue)) {
      throw new Error("Date values must be YYYY-MM-DD strings.");
    }
    return rawValue;
  }
  if (literalType === "time") {
    if (typeof rawValue !== "string" || !TIME_LITERAL.test(rawValue)) {
      throw new Error("Time values must be HH:MM:SS strings.");
    }
    return rawValue;
  }
  if (literalType === "datetime") {
    if (typeof rawValue !== "string" || !DATETIME_LITERAL.test(rawValue)) {
      throw new Error("Datetime values must be RFC 3339 strings with a timezone.");
    }
    return canonicalDatetime(rawValue);
  }
  if (literalType === "boolean") {
    if (typeof rawValue !== "boolean") {
      throw new Error("Boolean query literals must be JSON booleans.");
    }
    return rawValue;
  }
  if (literalType === "option") {
    return canonicalUuid(rawValue, "Choice values must be option UUID strings.");
  }
  if (literalType === "lookup" || literalType === "user") {
    return canonicalUuid(rawValue, "Lookup values must be UUID strings.");
  }
  throw new Error("Enter a supported query literal type.");
}

function canonicalDecimal(
  rawValue: unknown,
  configuration: Record<string, unknown>,
  queryType: string | undefined,
): string {
  if (typeof rawValue !== "string" || !DECIMAL_LITERAL.test(rawValue)) {
    throw new Error("Decimal query literals must be decimal strings.");
  }
  const scale = configuration.scale;
  if (
    (queryType === "decimal" || queryType === "currency" || queryType === "percentage") &&
    typeof scale === "number"
  ) {
    return padDecimalScale(rawValue, scale);
  }
  return rawValue;
}

function padDecimalScale(rawValue: string, scale: number): string {
  const negative = rawValue.startsWith("-");
  const unsigned = negative ? rawValue.slice(1) : rawValue;
  const [whole, fraction = ""] = unsigned.split(".");
  if (fraction.length > scale && /[1-9]/.test(fraction.slice(scale))) {
    throw new Error("Decimal query literals exceed the configured scale.");
  }
  const padded = `${whole}.${fraction.padEnd(scale, "0").slice(0, scale)}`;
  const canonical = scale === 0 ? whole : padded;
  if (canonical === "0" || canonical === `0.${"0".repeat(scale)}`) {
    return scale === 0 ? "0" : `0.${"0".repeat(scale)}`;
  }
  return negative ? `-${canonical}` : canonical;
}

function canonicalDatetime(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    throw new Error("Enter a valid datetime.");
  }
  const iso = parsed.toISOString();
  return iso.endsWith(".000Z") ? iso.replace(".000Z", "Z") : iso.replace(/\.(\d*?)0+Z$/, ".$1Z");
}

function decimalSortKey(value: string): string {
  const negative = value.startsWith("-");
  const unsigned = negative ? value.slice(1) : value;
  const [whole, fraction = ""] = unsigned.split(".");
  const digits = `${whole.padStart(40, "0")}${fraction.padEnd(20, "0")}`;
  return negative ? `0${digits}` : `1${digits}`;
}

function compareDecimalStrings(left: string, right: string): number {
  const leftKey = decimalSortKey(left);
  const rightKey = decimalSortKey(right);
  if (leftKey === rightKey) {
    return 0;
  }
  return leftKey > rightKey ? 1 : -1;
}

function canonicalUuid(value: unknown, message: string): string {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    throw new Error(message);
  }
  return value.toLowerCase();
}

function evaluate(
  node: QueryAstNode,
  payload: Record<string, unknown>,
  catalog: Map<string, CatalogField>,
  visits: { count: number },
): boolean {
  visits.count += 1;
  if (visits.count > MAX_EVAL_STEPS) {
    throw new Error("Query exceeds the maximum evaluation steps.");
  }
  if (node.op === "and") {
    return (node.args ?? []).every((child) => evaluate(child, payload, catalog, visits));
  }
  if (node.op === "or") {
    return (node.args ?? []).some((child) => evaluate(child, payload, catalog, visits));
  }
  if (node.op === "not") {
    return !evaluate(node.args?.[0] as QueryAstNode, payload, catalog, visits);
  }
  const fieldId = node.left?.fieldId ?? "";
  if (node.op === "is_missing") {
    return !Object.prototype.hasOwnProperty.call(payload, fieldId);
  }
  if (node.op === "is_null") {
    return Object.prototype.hasOwnProperty.call(payload, fieldId) && payload[fieldId] === null;
  }
  if (!Object.prototype.hasOwnProperty.call(payload, fieldId) || payload[fieldId] === null) {
    return false;
  }
  const field = catalog.get(fieldId);
  const queryType = field?.queryType ?? "";
  const configuration = field?.configuration ?? {};
  const leftValue = canonicalEvalValue(payload[fieldId], queryType, configuration);
  if (leftValue === MALFORMED) {
    return false;
  }
  const right = node.right;
  let rightValue: unknown;
  if (right && "fieldId" in right) {
    if (
      !Object.prototype.hasOwnProperty.call(payload, right.fieldId) ||
      payload[right.fieldId] === null
    ) {
      return false;
    }
    const rightField = catalog.get(right.fieldId);
    rightValue = canonicalEvalValue(
      payload[right.fieldId],
      rightField?.queryType ?? "",
      rightField?.configuration ?? {},
    );
    if (rightValue === MALFORMED) {
      return false;
    }
  } else if (right && "value" in right) {
    rightValue = right.value;
  } else {
    throw new Error("Query literals must declare type and value.");
  }
  return compare(node.op, leftValue, rightValue, queryType);
}

const MALFORMED = Symbol("malformed");

function canonicalEvalValue(
  value: unknown,
  queryType: string,
  configuration: Record<string, unknown>,
): unknown {
  try {
    if (queryType === "datetime") {
      if (typeof value !== "string") {
        return MALFORMED;
      }
      return canonicalDatetime(value);
    }
    if (queryType === "date") {
      if (typeof value !== "string" || !DATE_LITERAL.test(value)) {
        return MALFORMED;
      }
      return value;
    }
    if (queryType === "time") {
      if (typeof value !== "string" || !TIME_LITERAL.test(value)) {
        return MALFORMED;
      }
      return value;
    }
    if (queryType === "decimal" || queryType === "currency" || queryType === "percentage") {
      if (typeof value !== "string") {
        return MALFORMED;
      }
      return canonicalDecimal(value, configuration, queryType);
    }
    if (queryType === "option" || queryType === "lookup" || queryType === "user") {
      return canonicalUuid(
        value,
        queryType === "option"
          ? "Choice values must be option UUID strings."
          : "Lookup values must be UUID strings.",
      );
    }
    if (queryType === "option_list") {
      return canonicalOptionList(value);
    }
    return value;
  } catch {
    return MALFORMED;
  }
}

function compare(op: string, leftValue: unknown, rightValue: unknown, queryType: string): boolean {
  if (op === "eq") {
    return valuesEqual(leftValue, rightValue, queryType);
  }
  if (op === "ne") {
    return !valuesEqual(leftValue, rightValue, queryType);
  }
  if (op === "in") {
    return Array.isArray(rightValue)
      ? rightValue.some((item) => valuesEqual(leftValue, item, queryType))
      : false;
  }
  if (op === "contains") {
    if (queryType === "option_list") {
      return Array.isArray(leftValue) && leftValue.includes(rightValue);
    }
    return typeof leftValue === "string" && typeof rightValue === "string"
      ? leftValue.includes(rightValue)
      : false;
  }
  const leftCmp = orderedValue(leftValue, queryType);
  const rightCmp = orderedValue(rightValue, queryType);
  if (op === "gt") {
    return leftCmp > rightCmp;
  }
  if (op === "gte") {
    return leftCmp >= rightCmp;
  }
  if (op === "lt") {
    return leftCmp < rightCmp;
  }
  if (op === "lte") {
    return leftCmp <= rightCmp;
  }
  throw new Error("Enter an allowlisted query operator.");
}

function valuesEqual(leftValue: unknown, rightValue: unknown, queryType: string): boolean {
  if (queryType === "option_list") {
    return JSON.stringify(leftValue) === JSON.stringify(rightValue);
  }
  if (queryType === "decimal" || queryType === "currency" || queryType === "percentage") {
    return compareDecimalStrings(String(leftValue), String(rightValue)) === 0;
  }
  return leftValue === rightValue;
}

function orderedValue(value: unknown, queryType: string): number | string {
  if (queryType === "decimal" || queryType === "currency" || queryType === "percentage") {
    return decimalSortKey(String(value));
  }
  if (typeof value === "number" || typeof value === "string") {
    return value;
  }
  throw new Error("Ordered comparisons require a comparable value.");
}

function nodeCount(node: QueryAstNode): number {
  return 1 + (node.args ?? []).reduce((total, child) => total + nodeCount(child), 0);
}
