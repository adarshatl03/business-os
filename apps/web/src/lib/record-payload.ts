export type RecordFieldState = "missing" | "null" | "value";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function canonicalFieldId(value: string): string {
  if (!UUID_PATTERN.test(value)) {
    throw new Error("Record keys must be field UUID strings.");
  }
  return value.toLowerCase();
}

export function fieldState(payload: Record<string, unknown>, fieldId: string): RecordFieldState {
  const canonicalId = canonicalFieldId(fieldId);
  if (!Object.prototype.hasOwnProperty.call(payload, canonicalId)) {
    return "missing";
  }
  if (payload[canonicalId] === null) {
    return "null";
  }
  return "value";
}
