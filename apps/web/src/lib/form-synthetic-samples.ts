const TEXT_SAMPLES: Record<string, string> = {
  text: "Sample text",
  multiline: "Sample text",
  email: "preview@example.com",
  url: "https://example.com/preview",
  phone: "+15555550100",
};

const NUMERIC_TYPES = new Set(["decimal", "currency", "percentage"]);
const CHOICE_TYPES = new Set(["dropdown", "radio", "checkbox_group", "multi_select"]);
const MULTI_CHOICE_TYPES = new Set(["checkbox_group", "multi_select"]);
const EMPTY_TYPES = new Set([
  "user",
  "lookup",
  "attachment",
  "record_id",
  "created_at",
  "updated_at",
  "created_by",
  "updated_by",
  "auto_number",
  "workflow_status",
]);

export type SyntheticSampleField = {
  fieldType: string;
  configuration?: Record<string, unknown>;
  options?: Array<{ id: string }>;
};

function sampleScale(configuration: Record<string, unknown> | undefined): number {
  const scale = configuration?.scale;
  return typeof scale === "number" && Number.isInteger(scale) ? scale : 2;
}

function decimalSample(scale: number): string {
  if (scale <= 0) {
    return "1";
  }
  return `1.${"0".repeat(scale)}`;
}

export function syntheticSampleValue(field: SyntheticSampleField): unknown {
  const fieldType = field.fieldType;
  if (fieldType in TEXT_SAMPLES) {
    return TEXT_SAMPLES[fieldType];
  }
  if (fieldType === "integer") {
    return 1;
  }
  if (NUMERIC_TYPES.has(fieldType)) {
    return decimalSample(sampleScale(field.configuration));
  }
  if (fieldType === "date") {
    return "2026-01-15";
  }
  if (fieldType === "time") {
    return "09:00:00";
  }
  if (fieldType === "datetime") {
    return "2026-01-15T09:00:00Z";
  }
  if (fieldType === "boolean") {
    return false;
  }
  if (CHOICE_TYPES.has(fieldType)) {
    const first = field.options?.[0]?.id;
    if (!first) {
      return MULTI_CHOICE_TYPES.has(fieldType) ? [] : null;
    }
    return MULTI_CHOICE_TYPES.has(fieldType) ? [first] : first;
  }
  if (EMPTY_TYPES.has(fieldType)) {
    return null;
  }
  return null;
}

export function syntheticSampleValues(
  fields: Array<SyntheticSampleField & { id: string }>,
): Record<string, unknown> {
  return Object.fromEntries(fields.map((field) => [field.id, syntheticSampleValue(field)]));
}
