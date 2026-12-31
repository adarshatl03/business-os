"use client";

import {
  LookupSelector,
  type LookupAccess,
  type LookupDisplay,
} from "@/components/forms/lookup-selector";
import { Checkbox, Select, Textarea, TextField } from "@/components/ui/form-controls";

export const PILOT_FIELD_TYPES = [
  "text",
  "multiline",
  "email",
  "url",
  "phone",
  "integer",
  "decimal",
  "currency",
  "percentage",
  "date",
  "time",
  "datetime",
  "dropdown",
  "radio",
  "checkbox_group",
  "multi_select",
  "boolean",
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
] as const;

export type PilotFieldType = (typeof PILOT_FIELD_TYPES)[number];

export type FieldOption = {
  id: string;
  label: string;
};

export type RuntimeField = {
  id: string;
  label: string;
  fieldType: string;
  required?: boolean;
  options?: FieldOption[];
  configuration?: Record<string, unknown>;
};

export type FieldControlProps = {
  field: RuntimeField;
  value?: unknown;
  error?: string;
  disabled?: boolean;
  loading?: boolean;
  readOnly?: boolean;
  controlId?: string;
  organizationId?: string;
  lookupAccess?: LookupAccess;
  lookupDisplay?: LookupDisplay;
  onChange?: (value: unknown) => void;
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

function asString(value: unknown): string {
  if (value === undefined || value === null) {
    return "";
  }
  return String(value);
}

function datetimeLocalValue(value: unknown): string {
  const raw = asString(value);
  const match = raw.match(/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})/);
  return match ? match[1] : raw;
}

function asStringList(value: unknown): string[] {
  return Array.isArray(value) ? value.map((item) => String(item)) : [];
}

export function FieldControl({
  field,
  value,
  error,
  disabled = false,
  loading = false,
  readOnly = false,
  controlId,
  organizationId,
  lookupAccess = "isolated",
  lookupDisplay,
  onChange,
}: FieldControlProps) {
  const locked = disabled || loading || readOnly || SYSTEM_TYPES.has(field.fieldType);
  const inputId = controlId ?? `field-${field.id}`;

  if (loading) {
    return (
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium">{field.label}</p>
        <p role="status">Loading {field.label}…</p>
      </div>
    );
  }

  if (!(PILOT_FIELD_TYPES as readonly string[]).includes(field.fieldType)) {
    return (
      <p role="alert" className="text-sm text-red-700">
        Unsupported field type.
      </p>
    );
  }

  if (field.fieldType === "multiline") {
    return (
      <Textarea
        id={inputId}
        label={field.label}
        required={field.required}
        error={error}
        disabled={locked}
        value={asString(value)}
        onChange={(event) => onChange?.(event.target.value)}
      />
    );
  }

  if (field.fieldType === "boolean") {
    return (
      <Checkbox
        id={inputId}
        label={field.label}
        error={error}
        disabled={locked}
        checked={Boolean(value)}
        onChange={(event) => onChange?.(event.target.checked)}
      />
    );
  }

  if (field.fieldType === "user" || field.fieldType === "lookup") {
    const targetEntityId =
      typeof field.configuration?.targetEntityId === "string"
        ? field.configuration.targetEntityId
        : undefined;
    return (
      <LookupSelector
        fieldId={inputId}
        label={field.label}
        fieldType={field.fieldType}
        required={field.required}
        error={error}
        disabled={locked}
        value={value}
        organizationId={organizationId}
        targetEntityId={targetEntityId}
        lookupAccess={lookupAccess}
        lookupDisplay={lookupDisplay}
        onChange={onChange}
      />
    );
  }

  if (field.fieldType === "dropdown") {
    return (
      <Select
        id={inputId}
        label={field.label}
        required={field.required}
        error={error}
        disabled={locked}
        value={asString(value)}
        placeholder="Select"
        options={(field.options ?? []).map((option) => ({
          value: option.id,
          label: option.label,
        }))}
        onChange={(event) => onChange?.(event.target.value)}
      />
    );
  }

  if (field.fieldType === "radio") {
    return (
      <fieldset className="flex flex-col gap-2" disabled={locked}>
        <legend className="text-sm font-medium">{field.label}</legend>
        {(field.options ?? []).map((option) => (
          <label key={option.id} className="flex items-center gap-2 text-sm">
            <input
              type="radio"
              name={inputId}
              value={option.id}
              checked={asString(value) === option.id}
              disabled={locked}
              onChange={() => onChange?.(option.id)}
            />
            {option.label}
          </label>
        ))}
        {error ? (
          <span role="alert" className="text-sm text-red-700">
            {error}
          </span>
        ) : null}
      </fieldset>
    );
  }

  if (field.fieldType === "checkbox_group" || field.fieldType === "multi_select") {
    const selected = new Set(asStringList(value));
    if (field.fieldType === "multi_select") {
      return (
        <label className="flex flex-col gap-1 text-sm">
          {field.label}
          <select
            id={inputId}
            multiple
            disabled={locked}
            value={[...selected]}
            aria-invalid={Boolean(error)}
            onChange={(event) =>
              onChange?.(Array.from(event.target.selectedOptions).map((option) => option.value))
            }
          >
            {(field.options ?? []).map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
          {error ? (
            <span role="alert" className="text-red-700">
              {error}
            </span>
          ) : null}
        </label>
      );
    }
    return (
      <fieldset className="flex flex-col gap-2" disabled={locked}>
        <legend className="text-sm font-medium">{field.label}</legend>
        {(field.options ?? []).map((option) => (
          <label key={option.id} className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={selected.has(option.id)}
              disabled={locked}
              onChange={(event) => {
                const next = new Set(selected);
                if (event.target.checked) {
                  next.add(option.id);
                } else {
                  next.delete(option.id);
                }
                onChange?.([...next]);
              }}
            />
            {option.label}
          </label>
        ))}
        {error ? (
          <span role="alert" className="text-sm text-red-700">
            {error}
          </span>
        ) : null}
      </fieldset>
    );
  }

  if (field.fieldType === "attachment") {
    return (
      <div className="flex flex-col gap-1">
        <label className="text-sm font-medium" htmlFor={inputId}>
          {field.label}
        </label>
        <input id={inputId} type="file" disabled aria-invalid={Boolean(error)} />
        <p className="text-sm text-zinc-600">Attachment upload is not available yet.</p>
        {error ? (
          <span role="alert" className="text-sm text-red-700">
            {error}
          </span>
        ) : null}
      </div>
    );
  }

  const inputType =
    field.fieldType === "email"
      ? "email"
      : field.fieldType === "url"
        ? "url"
        : field.fieldType === "phone"
          ? "tel"
          : field.fieldType === "date"
            ? "date"
            : field.fieldType === "time"
              ? "time"
              : "text";

  return (
    <TextField
      id={inputId}
      label={field.label}
      required={field.required}
      error={error}
      disabled={locked}
      type={field.fieldType === "datetime" ? "datetime-local" : inputType}
      inputMode={
        field.fieldType === "integer" ||
        field.fieldType === "decimal" ||
        field.fieldType === "currency" ||
        field.fieldType === "percentage"
          ? "decimal"
          : undefined
      }
      value={field.fieldType === "datetime" ? datetimeLocalValue(value) : asString(value)}
      onChange={(event) => onChange?.(event.target.value)}
    />
  );
}
