const FORMULA_PREFIXES = ["=", "+", "-", "@", "\t", "\r"] as const;
const NUMERIC_CELL = /^-?\d+(?:\.\d+)?$/;

export function neutralizeSpreadsheetCell(value: unknown, preserveNumeric = false): string {
  const text = value == null ? "" : String(value);
  if (preserveNumeric && NUMERIC_CELL.test(text)) {
    return text;
  }
  const candidate = text.replace(/^ +/, "");
  if (
    text.startsWith("\t") ||
    text.startsWith("\r") ||
    FORMULA_PREFIXES.some((prefix) => candidate.startsWith(prefix))
  ) {
    return `'${text}`;
  }
  return text;
}
