"use client";

import { useMemo, useState } from "react";

import { Button, Checkbox, Select, TextField } from "@/components/ui/form-controls";
import { conditionTypeForField, operatorsForConditionType } from "@/lib/condition-ast";
import {
  defaultClause,
  documentFromDraft,
  draftFromDocument,
  emptyConditionDraft,
  type ConditionDraft,
  type ConditionEditorField,
} from "@/lib/condition-document";
import type { ConditionDocument } from "@/lib/condition-ast";

const NULL_OPS = new Set(["is_null", "is_missing"]);

export function ConditionEditor({
  idPrefix,
  fields,
  value,
  onChange,
  disabled = false,
}: {
  idPrefix: string;
  fields: ConditionEditorField[];
  value: unknown;
  onChange: (document: ConditionDocument | null, error: string | null) => void;
  disabled?: boolean;
}) {
  const [draft, setDraft] = useState<ConditionDraft>(() => {
    if (value) {
      return draftFromDocument(value, fields) ?? emptyConditionDraft(fields);
    }
    return emptyConditionDraft(fields);
  });
  const [error, setError] = useState<string | null>(null);
  const unsupported = value != null && draftFromDocument(value, fields) === null;

  const fieldOptions = useMemo(
    () => fields.map((field) => ({ value: field.id, label: field.label })),
    [fields],
  );

  function emit(next: ConditionDraft) {
    setDraft(next);
    try {
      const document = documentFromDraft(next, fields);
      setError(null);
      onChange(document, null);
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "Enter a valid condition.";
      setError(message);
      onChange(null, message);
    }
  }

  if (fields.length === 0) {
    return <p>Add a stored field before creating a condition.</p>;
  }

  return (
    <fieldset
      className="flex flex-col gap-3 rounded border border-zinc-200 p-3"
      disabled={disabled}
    >
      <legend className="text-sm font-medium">Condition</legend>
      {unsupported ? (
        <p className="text-sm text-zinc-600">
          This condition uses nested groups. Saving keeps the stored document after validation.
        </p>
      ) : null}
      {draft.clauses.length > 1 ? (
        <Select
          id={`${idPrefix}-combine`}
          label="Combine clauses"
          value={draft.combine}
          options={[
            { value: "and", label: "All clauses (and)" },
            { value: "or", label: "Any clause (or)" },
          ]}
          onChange={(event) =>
            emit({ ...draft, combine: event.target.value === "or" ? "or" : "and" })
          }
        />
      ) : null}
      {draft.clauses.map((clause, index) => {
        const field = fields.find((item) => item.id === clause.fieldId) ?? fields[0];
        const queryType = conditionTypeForField(field.type);
        const operators = operatorsForConditionType(queryType);
        return (
          <div key={`${idPrefix}-clause-${index}`} className="flex flex-col gap-2">
            <Select
              id={`${idPrefix}-field-${index}`}
              label={`Clause ${index + 1} field`}
              value={clause.fieldId}
              options={fieldOptions}
              onChange={(event) => {
                const nextField = fields.find((item) => item.id === event.target.value) ?? field;
                const next = [...draft.clauses];
                next[index] = defaultClause(nextField);
                emit({ ...draft, clauses: next });
              }}
            />
            <Select
              id={`${idPrefix}-op-${index}`}
              label={`Clause ${index + 1} operator`}
              value={clause.op}
              options={operators.map((op) => ({ value: op, label: op }))}
              onChange={(event) => {
                const next = [...draft.clauses];
                next[index] = { ...clause, op: event.target.value, rawValue: clause.rawValue };
                emit({ ...draft, clauses: next });
              }}
            />
            {NULL_OPS.has(clause.op) ? null : field.options && field.options.length > 0 ? (
              <Select
                id={`${idPrefix}-value-${index}`}
                label={`Clause ${index + 1} value`}
                value={clause.rawValue}
                options={field.options.map((option) => ({
                  value: option.id,
                  label: option.label,
                }))}
                onChange={(event) => {
                  const next = [...draft.clauses];
                  next[index] = { ...clause, rawValue: event.target.value };
                  emit({ ...draft, clauses: next });
                }}
              />
            ) : (
              <TextField
                id={`${idPrefix}-value-${index}`}
                label={`Clause ${index + 1} value`}
                value={clause.rawValue}
                onChange={(event) => {
                  const next = [...draft.clauses];
                  next[index] = { ...clause, rawValue: event.target.value };
                  emit({ ...draft, clauses: next });
                }}
              />
            )}
            <Checkbox
              id={`${idPrefix}-not-${index}`}
              label={`Negate clause ${index + 1}`}
              checked={clause.negated}
              onChange={(event) => {
                const next = [...draft.clauses];
                next[index] = { ...clause, negated: event.target.checked };
                emit({ ...draft, clauses: next });
              }}
            />
            {draft.clauses.length > 1 ? (
              <Button
                type="button"
                onClick={() =>
                  emit({
                    ...draft,
                    clauses: draft.clauses.filter((_, clauseIndex) => clauseIndex !== index),
                  })
                }
              >
                Remove clause {index + 1}
              </Button>
            ) : null}
          </div>
        );
      })}
      <Button
        type="button"
        onClick={() => emit({ ...draft, clauses: [...draft.clauses, defaultClause(fields[0])] })}
      >
        Add clause
      </Button>
      {error ? (
        <p className="text-sm text-red-700" role="alert">
          {error}
        </p>
      ) : null}
    </fieldset>
  );
}
