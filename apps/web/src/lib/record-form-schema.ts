import { z } from "zod";

export type RecordFormField = {
  id: string;
  label: string;
  fieldType: string;
  required?: boolean;
  readOnly?: boolean;
  options?: { id: string; label: string }[];
};

const SYSTEM_TYPES = new Set([
  "record_id",
  "created_at",
  "updated_at",
  "created_by",
  "updated_by",
  "auto_number",
  "workflow_status",
]);

const MULTI_TYPES = new Set(["checkbox_group", "multi_select"]);
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const TIME_PATTERN = /^\d{2}:\d{2}(:\d{2})?$/;
const DATETIME_PATTERN = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})?$/;
const INTEGER_PATTERN = /^-?\d+$/;
const DECIMAL_PATTERN = /^-?\d+(\.\d+)?$/;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function isBlank(fieldType: string, value: unknown): boolean {
  if (value === undefined || value === null) {
    return true;
  }
  if (typeof value === "string" && value.trim() === "") {
    return true;
  }
  if (MULTI_TYPES.has(fieldType) && Array.isArray(value) && value.length === 0) {
    return true;
  }
  return false;
}

function fieldSchema(field: RecordFormField): z.ZodType {
  if (SYSTEM_TYPES.has(field.fieldType) || field.readOnly || field.fieldType === "attachment") {
    return z.unknown().optional();
  }

  return z.unknown().superRefine((value, context) => {
    if (isBlank(field.fieldType, value)) {
      if (field.required) {
        context.addIssue({ code: "custom", message: "This field is required." });
      }
      return;
    }

    if (field.fieldType === "boolean") {
      if (typeof value !== "boolean") {
        context.addIssue({ code: "custom", message: "Enter a yes or no value." });
      }
      return;
    }

    if (MULTI_TYPES.has(field.fieldType)) {
      if (!Array.isArray(value) || value.some((item) => typeof item !== "string")) {
        context.addIssue({ code: "custom", message: "Choose valid options." });
      }
      return;
    }

    if (typeof value !== "string") {
      context.addIssue({ code: "custom", message: "Enter a valid value." });
      return;
    }

    if ((field.fieldType === "lookup" || field.fieldType === "user") && !UUID_PATTERN.test(value)) {
      context.addIssue({ code: "custom", message: "Choose a valid lookup." });
    }

    if (field.fieldType === "email" && !EMAIL_PATTERN.test(value)) {
      context.addIssue({ code: "custom", message: "Enter a valid email address." });
    }
    if (field.fieldType === "integer" && !INTEGER_PATTERN.test(value)) {
      context.addIssue({ code: "custom", message: "Enter a whole number." });
    }
    if (
      (field.fieldType === "decimal" ||
        field.fieldType === "currency" ||
        field.fieldType === "percentage") &&
      !DECIMAL_PATTERN.test(value)
    ) {
      context.addIssue({ code: "custom", message: "Enter a decimal value." });
    }
    if (field.fieldType === "date" && !DATE_PATTERN.test(value)) {
      context.addIssue({ code: "custom", message: "Enter a date as YYYY-MM-DD." });
    }
    if (field.fieldType === "time" && !TIME_PATTERN.test(value)) {
      context.addIssue({ code: "custom", message: "Enter a time as HH:MM." });
    }
    if (field.fieldType === "datetime" && !DATETIME_PATTERN.test(value)) {
      context.addIssue({ code: "custom", message: "Enter a date and time." });
    }
  });
}

export function buildRecordFormSchema(fields: RecordFormField[]) {
  const shape: Record<string, z.ZodType> = {};
  for (const field of fields) {
    shape[field.id] = fieldSchema(field);
  }
  return z.object(shape);
}

export function defaultRecordFormValues(
  fields: RecordFormField[],
  samples: Record<string, unknown> = {},
): Record<string, unknown> {
  const values: Record<string, unknown> = {};
  for (const field of fields) {
    if (Object.prototype.hasOwnProperty.call(samples, field.id)) {
      values[field.id] = samples[field.id];
      continue;
    }
    if (field.fieldType === "boolean") {
      values[field.id] = false;
      continue;
    }
    if (MULTI_TYPES.has(field.fieldType)) {
      values[field.id] = [];
      continue;
    }
    values[field.id] = "";
  }
  return values;
}
