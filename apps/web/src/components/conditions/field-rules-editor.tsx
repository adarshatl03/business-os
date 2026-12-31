"use client";

import { useState } from "react";

import { ConditionEditor } from "@/components/conditions/condition-editor";
import { Button, Select, TextField } from "@/components/ui/form-controls";
import { parseConditionDocument, type ConditionDocument } from "@/lib/condition-ast";
import {
  documentFromDraft,
  emptyConditionDraft,
  queryFieldsForEditor,
  type ConditionEditorField,
} from "@/lib/condition-document";

const RULE_KINDS = [
  { value: "requiredWhen", label: "Required when" },
  { value: "readOnlyWhen", label: "Read-only when" },
  { value: "visibleWhen", label: "Visible when" },
  { value: "defaultWhen", label: "Default when" },
  { value: "constraint", label: "Constraint" },
] as const;

type RuleKind = (typeof RULE_KINDS)[number]["value"];

export type FieldRule = {
  kind: RuleKind;
  condition: ConditionDocument;
  message?: string;
  value?: unknown;
};

export function FieldRulesEditor({
  fields,
  targetField,
  value,
  onSave,
}: {
  fields: ConditionEditorField[];
  targetField: ConditionEditorField;
  value: unknown;
  onSave: (rules: FieldRule[]) => Promise<void>;
}) {
  const [rules, setRules] = useState<FieldRule[]>(() => normalizeStoredRules(value, fields));
  const [conditionErrors, setConditionErrors] = useState<Record<number, string | null>>({});
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  function updateRule(index: number, patch: Partial<FieldRule>) {
    setRules((current) =>
      current.map((rule, ruleIndex) => (ruleIndex === index ? { ...rule, ...patch } : rule)),
    );
  }

  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-lg font-medium">Field rules</h2>
      <p className="text-sm text-zinc-600">
        Rules use the shared condition editor. Invalid conditions are rejected before the draft is
        saved. Publish APIs remain later work and will reuse the same validation.
      </p>
      {rules.length === 0 ? <p>No field rules yet.</p> : null}
      {rules.map((rule, index) => (
        <div
          key={`rule-${index}`}
          className="flex flex-col gap-3 rounded border border-zinc-200 p-3"
        >
          <Select
            id={`field-rule-kind-${index}`}
            label={`Rule ${index + 1} kind`}
            value={rule.kind}
            options={[...RULE_KINDS]}
            onChange={(event) => updateRule(index, { kind: event.target.value as RuleKind })}
          />
          <ConditionEditor
            idPrefix={`field-rule-${index}`}
            fields={fields}
            value={rule.condition}
            onChange={(document, nextError) => {
              if (document) {
                updateRule(index, { condition: document });
              }
              setConditionErrors((current) => ({ ...current, [index]: nextError }));
            }}
          />
          {rule.kind === "constraint" ? (
            <TextField
              id={`field-rule-message-${index}`}
              label={`Rule ${index + 1} message`}
              value={rule.message ?? ""}
              onChange={(event) => updateRule(index, { message: event.target.value })}
            />
          ) : null}
          {rule.kind === "defaultWhen" ? (
            <TextField
              id={`field-rule-default-${index}`}
              label={`Rule ${index + 1} default value`}
              value={rule.value == null ? "" : String(rule.value)}
              onChange={(event) => updateRule(index, { value: event.target.value })}
            />
          ) : null}
          <Button
            type="button"
            onClick={() => {
              setRules((current) => current.filter((_, ruleIndex) => ruleIndex !== index));
              setConditionErrors({});
              setError(null);
            }}
          >
            Remove rule {index + 1}
          </Button>
        </div>
      ))}
      <Button
        type="button"
        onClick={() => {
          try {
            const condition = documentFromDraft(emptyConditionDraft(fields), fields);
            setRules((current) => [...current, { kind: "requiredWhen", condition }]);
            setError(null);
          } catch (caught) {
            setError(caught instanceof Error ? caught.message : "Enter a valid condition.");
          }
        }}
      >
        Add field rule
      </Button>
      <Button
        type="button"
        onClick={async () => {
          setError(null);
          setStatus(null);
          try {
            const firstConditionError = Object.values(conditionErrors).find(
              (item) => item !== null && item !== undefined,
            );
            if (firstConditionError) {
              throw new Error(firstConditionError);
            }
            const next = rules.map((rule, index) => validateRule(rule, fields, targetField, index));
            await onSave(next);
            setStatus("Field rules saved.");
          } catch (caught) {
            setError(caught instanceof Error ? caught.message : "Field rules could not be saved.");
          }
        }}
      >
        Save field rules
      </Button>
      {error ? (
        <p className="text-sm text-red-700" role="alert">
          {error}
        </p>
      ) : null}
      {status ? <p role="status">{status}</p> : null}
    </section>
  );
}

function normalizeStoredRules(value: unknown, fields: ConditionEditorField[]): FieldRule[] {
  if (!Array.isArray(value)) {
    return [];
  }
  const rules: FieldRule[] = [];
  for (const item of value) {
    if (typeof item !== "object" || item === null || Array.isArray(item)) {
      continue;
    }
    const rule = item as Record<string, unknown>;
    if (!RULE_KINDS.some((kind) => kind.value === rule.kind)) {
      continue;
    }
    rules.push({
      kind: rule.kind as RuleKind,
      condition: parseConditionDocument(rule.condition, queryFieldsForEditor(fields)),
      message: typeof rule.message === "string" ? rule.message : undefined,
      value: rule.value,
    });
  }
  return rules;
}

function validateRule(
  rule: FieldRule,
  fields: ConditionEditorField[],
  targetField: ConditionEditorField,
  index: number,
): FieldRule {
  const condition = parseConditionDocument(rule.condition, queryFieldsForEditor(fields));
  if (rule.kind === "constraint") {
    const message = (rule.message ?? "").trim();
    if (message.length < 1 || message.length > 200) {
      throw new Error(`Rule ${index + 1} needs a constraint message of 1-200 characters.`);
    }
    return { kind: rule.kind, condition, message };
  }
  if (rule.kind === "defaultWhen") {
    if (rule.value === undefined || rule.value === "") {
      throw new Error(`Rule ${index + 1} needs a default value.`);
    }
    return {
      kind: rule.kind,
      condition,
      value: coerceDefaultValue(targetField, rule.value),
    };
  }
  return { kind: rule.kind, condition };
}

function coerceDefaultValue(field: ConditionEditorField, value: unknown): unknown {
  const raw = String(value);
  if (field.type === "integer") {
    if (!/^-?(?:0|[1-9][0-9]*)$/.test(raw)) {
      throw new Error("Integer defaults must be JSON integers.");
    }
    return Number(raw);
  }
  if (field.type === "boolean") {
    if (raw === "true") {
      return true;
    }
    if (raw === "false") {
      return false;
    }
    throw new Error("Boolean defaults must be true or false.");
  }
  return raw;
}
