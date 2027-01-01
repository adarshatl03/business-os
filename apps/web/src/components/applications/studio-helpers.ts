import { IdentityApiError } from "@/lib/identity-api";

export function fieldMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    if (error.status === 403) {
      return "Application configuration requires the builder role.";
    }
    if (error.code === "DRAFT_REVISION_CONFLICT") {
      return "This draft changed. Reload and try again.";
    }
    if (error.issues[0]?.message) {
      return error.issues[0].message;
    }
    return error.fields[0]?.message ?? error.message;
  }
  return "The request could not be completed.";
}

export const FIELD_TYPES = [
  { value: "text", label: "Text" },
  { value: "multiline", label: "Multiline" },
  { value: "email", label: "Email" },
  { value: "url", label: "URL" },
  { value: "phone", label: "Phone" },
  { value: "integer", label: "Integer" },
  { value: "decimal", label: "Decimal" },
  { value: "currency", label: "Currency" },
  { value: "percentage", label: "Percentage" },
  { value: "date", label: "Date" },
  { value: "time", label: "Time" },
  { value: "datetime", label: "Datetime" },
  { value: "dropdown", label: "Dropdown" },
  { value: "radio", label: "Radio" },
  { value: "checkbox_group", label: "Checkbox group" },
  { value: "multi_select", label: "Multi-select" },
  { value: "boolean", label: "Boolean" },
  { value: "user", label: "User" },
  { value: "lookup", label: "Lookup" },
  { value: "attachment", label: "Attachment" },
  { value: "record_id", label: "Record ID" },
  { value: "created_at", label: "Created at" },
  { value: "updated_at", label: "Updated at" },
  { value: "created_by", label: "Created by" },
  { value: "updated_by", label: "Updated by" },
  { value: "auto_number", label: "Auto-number" },
  { value: "workflow_status", label: "Workflow status" },
] as const;

export const CHOICE_TYPES = new Set(["dropdown", "radio", "checkbox_group", "multi_select"]);

export const SYSTEM_TYPES = new Set([
  "record_id",
  "created_at",
  "updated_at",
  "created_by",
  "updated_by",
  "auto_number",
  "workflow_status",
]);
