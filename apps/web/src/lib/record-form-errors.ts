import { IdentityApiError, type ApiFieldError } from "@/lib/identity-api";

export type RecordFormErrorMap = {
  fieldErrors: Record<string, string>;
  formError: string | null;
};

const FORM_CODE_MESSAGES: Record<string, string> = {
  UNIQUE_CONFLICT: "A unique value is already in use.",
  RECORD_VERSION_CONFLICT: "This record changed. Reload and try again.",
  SCHEMA_VERSION_CONFLICT: "The published schema changed. Reload and try again.",
  FORBIDDEN: "You cannot change this record.",
  IDEMPOTENCY_KEY_REUSED: "This submission was already used with different values.",
};

function fieldKey(error: ApiFieldError): string | null {
  if (typeof error.fieldId === "string" && error.fieldId) {
    return error.fieldId;
  }
  if (typeof error.field === "string" && error.field) {
    return error.field;
  }
  return null;
}

export function mapRecordFormErrors(
  error: unknown,
  visibleFieldIds: Iterable<string>,
): RecordFormErrorMap {
  if (!(error instanceof IdentityApiError)) {
    return { fieldErrors: {}, formError: "The request could not be completed." };
  }

  const visible = new Set(visibleFieldIds);
  const fieldErrors: Record<string, string> = {};
  let omitted = false;
  for (const item of error.fields) {
    const key = fieldKey(item);
    if (key && visible.has(key)) {
      fieldErrors[key] = item.message;
      continue;
    }
    if (key) {
      omitted = true;
    }
  }

  if (Object.keys(fieldErrors).length > 0 || omitted) {
    return {
      fieldErrors,
      formError: "Please correct the highlighted fields.",
    };
  }

  return {
    fieldErrors,
    formError: FORM_CODE_MESSAGES[error.code] ?? error.message,
  };
}
