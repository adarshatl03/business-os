"use client";

import { useEffect, useMemo } from "react";
import { useForm, useWatch } from "react-hook-form";

import { FormLayout } from "@/components/forms/form-layout";
import type { LookupAccess, LookupDisplay } from "@/components/forms/lookup-selector";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button } from "@/components/ui/form-controls";
import type { FormMode } from "@/lib/form-definition";
import {
  evaluateRuntimeFields,
  filterLayoutByVisibleFields,
  RULE_EVAL_ERROR,
} from "@/lib/form-field-rules";
import { mapRecordFormErrors } from "@/lib/record-form-errors";
import {
  buildRecordFormSchema,
  defaultRecordFormValues,
  type RecordFormField,
} from "@/lib/record-form-schema";

export type RuntimeFormField = RecordFormField & {
  access?: "read" | "write";
  validation?: unknown;
  configuration?: Record<string, unknown>;
};

export function FormRuntime({
  mode,
  layout,
  fields,
  values,
  submitLabel,
  disabled = false,
  statusMessage,
  organizationId,
  lookupAccess = "isolated",
  lookups,
  onSubmit,
}: {
  mode: FormMode;
  layout: Parameters<typeof FormLayout>[0]["nodes"];
  fields: RuntimeFormField[];
  values?: Record<string, unknown>;
  submitLabel: string;
  disabled?: boolean;
  statusMessage?: string | null;
  organizationId?: string;
  lookupAccess?: LookupAccess;
  lookups?: Record<string, LookupDisplay>;
  onSubmit?: (values: Record<string, unknown>) => Promise<void> | void;
}) {
  const view = mode === "view";
  const baseFields = useMemo(
    () =>
      fields.map((field) => ({
        ...field,
        readOnly: view || Boolean(field.readOnly) || field.access === "read",
      })),
    [fields, view],
  );
  const fieldKey = baseFields
    .map(
      (field) =>
        `${field.id}:${field.readOnly ? "1" : "0"}:${JSON.stringify(field.validation ?? [])}`,
    )
    .join(",");
  const form = useForm<Record<string, unknown>>({
    defaultValues: defaultRecordFormValues(baseFields, values),
  });
  const watchedValues = useWatch({ control: form.control });
  const currentValues = { ...form.getValues(), ...watchedValues };
  let evaluated = baseFields.map((field) => ({
    ...field,
    visible: true,
    required: Boolean(field.required),
    readOnly: Boolean(field.readOnly),
    constraintError: null as string | null,
  }));
  let ruleError: string | null = null;
  try {
    evaluated = evaluateRuntimeFields(baseFields, currentValues, { view });
  } catch (caught) {
    ruleError = caught instanceof Error ? caught.message : RULE_EVAL_ERROR;
    evaluated = evaluated.map((field) => ({
      ...field,
      visible: false,
      readOnly: true,
    }));
  }
  const visibleFields = evaluated.filter((field) => field.visible);
  const visibleFieldIds = visibleFields.map((field) => field.id);
  const fieldsById = Object.fromEntries(
    visibleFields.map((field) => [
      field.id,
      {
        ...field,
        required: field.required,
        readOnly: field.readOnly,
      },
    ]),
  );
  const presentIds = new Set(fields.map((field) => field.id));
  const visibleLayout = filterLayoutByVisibleFields(
    filterLayoutByVisibleFields(layout, presentIds),
    new Set(visibleFieldIds),
  );

  useEffect(() => {
    form.reset(defaultRecordFormValues(baseFields, values));
    // fieldKey captures the visible field identity, read-only state and rules.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fieldKey, form, mode, values]);

  return (
    <form
      className="flex flex-col gap-3"
      noValidate
      onSubmit={async (event) => {
        event.preventDefault();
        const submitted = form.getValues();
        form.clearErrors();
        if (ruleError) {
          form.setError("root", { type: "rules", message: ruleError });
          return;
        }
        const nextEvaluated = evaluateRuntimeFields(baseFields, submitted, { view });
        const nextVisible = nextEvaluated.filter((field) => field.visible);
        const parsed = buildRecordFormSchema(nextVisible).safeParse(
          Object.fromEntries(nextVisible.map((field) => [field.id, submitted[field.id]])),
        );
        if (!parsed.success) {
          for (const issue of parsed.error.issues) {
            const fieldId = String(issue.path[0] ?? "");
            if (fieldId) {
              form.setError(fieldId, { type: "schema", message: issue.message });
            }
          }
          return;
        }
        for (const field of nextVisible) {
          if (field.constraintError) {
            form.setError(field.id, { type: "constraint", message: field.constraintError });
          }
        }
        if (nextVisible.some((field) => field.constraintError)) {
          return;
        }
        try {
          await onSubmit?.(
            Object.fromEntries(nextVisible.map((field) => [field.id, submitted[field.id]])),
          );
        } catch (caught) {
          const mapped = mapRecordFormErrors(
            caught,
            nextVisible.map((field) => field.id),
          );
          for (const [fieldId, message] of Object.entries(mapped.fieldErrors)) {
            form.setError(fieldId, { type: "server", message });
          }
          if (mapped.formError) {
            form.setError("root", { type: "server", message: mapped.formError });
          }
        }
      }}
    >
      <FormLayout
        idPrefix="runtime"
        nodes={visibleLayout}
        fieldsById={fieldsById}
        values={watchedValues}
        errors={Object.fromEntries(
          Object.entries(form.formState.errors)
            .filter(([key, error]) => key !== "root" && error?.message)
            .map(([key, error]) => [key, String(error?.message)]),
        )}
        disabled={disabled || form.formState.isSubmitting}
        readOnly={view}
        lookupContext={{ organizationId, lookupAccess, lookups }}
        onChange={(fieldId, value) => {
          form.setValue(fieldId, value, { shouldDirty: true, shouldValidate: false });
        }}
      />
      <FormAlert message={form.formState.errors.root?.message ?? ruleError} />
      <FormStatus message={statusMessage ?? null} />
      {view ? null : (
        <Button type="submit" disabled={disabled || form.formState.isSubmitting}>
          {submitLabel}
        </Button>
      )}
    </form>
  );
}
