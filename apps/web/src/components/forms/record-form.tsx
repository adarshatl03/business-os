"use client";

import { useRef } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { Controller, useForm } from "react-hook-form";

import { FieldControl } from "@/components/forms/field-registry";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button } from "@/components/ui/form-controls";
import { mapRecordFormErrors } from "@/lib/record-form-errors";
import {
  buildRecordFormSchema,
  defaultRecordFormValues,
  type RecordFormField,
} from "@/lib/record-form-schema";

export function RecordForm({
  fields,
  defaultValues,
  submitLabel,
  disabled = false,
  readOnly = false,
  statusMessage,
  onSubmit,
}: {
  fields: RecordFormField[];
  defaultValues?: Record<string, unknown>;
  submitLabel: string;
  disabled?: boolean;
  readOnly?: boolean;
  statusMessage?: string | null;
  onSubmit?: (values: Record<string, unknown>) => Promise<void> | void;
}) {
  const schema = buildRecordFormSchema(fields);
  const form = useForm<Record<string, unknown>>({
    resolver: zodResolver(schema),
    defaultValues: defaultRecordFormValues(fields, defaultValues),
  });
  const visibleFieldIds = fields.map((field) => field.id);
  const submittingRef = useRef(false);

  return (
    <form
      className="flex flex-col gap-3"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        void form.handleSubmit(async (values) => {
          if (submittingRef.current) {
            return;
          }
          submittingRef.current = true;
          form.clearErrors();
          try {
            await onSubmit?.(values);
          } catch (caught) {
            const mapped = mapRecordFormErrors(caught, visibleFieldIds);
            for (const [fieldId, message] of Object.entries(mapped.fieldErrors)) {
              form.setError(fieldId, { type: "server", message });
            }
            if (mapped.formError) {
              form.setError("root", { type: "server", message: mapped.formError });
            }
          } finally {
            submittingRef.current = false;
          }
        })(event);
      }}
    >
      {fields.map((field) => (
        <Controller
          key={field.id}
          name={field.id}
          control={form.control}
          render={({ field: control, fieldState }) => (
            <FieldControl
              field={field}
              controlId={`form-field-${field.id}`}
              value={control.value}
              error={fieldState.error?.message}
              disabled={disabled || form.formState.isSubmitting}
              readOnly={readOnly || Boolean(field.readOnly)}
              onChange={control.onChange}
            />
          )}
        />
      ))}
      <FormAlert message={form.formState.errors.root?.message ?? null} />
      <FormStatus message={statusMessage ?? null} />
      {readOnly ? null : (
        <Button type="submit" disabled={disabled || form.formState.isSubmitting}>
          {submitLabel}
        </Button>
      )}
    </form>
  );
}
