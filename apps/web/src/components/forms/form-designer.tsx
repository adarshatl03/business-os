"use client";

import { useEffect, useMemo, useState } from "react";

import { fieldMessage } from "@/components/applications/studio-helpers";
import { FormLayout } from "@/components/forms/form-layout";
import { FormRuntime } from "@/components/forms/form-runtime";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, Select, TextField } from "@/components/ui/form-controls";
import {
  createEntityForm,
  getDraftFormRuntime,
  listEntityForms,
  updateEntityFormDraft,
  type EntityField,
  type EntityForm,
  type FormRuntime as FormRuntimePayload,
} from "@/lib/application-api";
import {
  parseFormDefinition,
  parseFormLayout,
  type FormLayoutNode,
  type FormMode,
} from "@/lib/form-definition";
import {
  collectPlacedFieldIds,
  findLayoutNode,
  insertLayoutNode,
  moveLayoutNode,
  newLayoutId,
  removeLayoutNode,
  updateLayoutNode,
} from "@/lib/form-layout";

function nodeTitle(node: FormLayoutNode, fields: EntityField[]): string {
  if (node.kind === "field") {
    return fields.find((field) => field.id === node.fieldId)?.label ?? "Field";
  }
  if (node.kind === "columns") {
    return `${node.count ?? 1}-column row`;
  }
  return node.label ?? node.kind;
}

function DesignerNode({
  node,
  fields,
  selectedId,
  onSelect,
  onMove,
  onRemove,
  onChange,
}: {
  node: FormLayoutNode;
  fields: EntityField[];
  selectedId: string | null;
  onSelect: (nodeId: string) => void;
  onMove: (nodeId: string, direction: -1 | 1) => void;
  onRemove: (nodeId: string) => void;
  onChange: (nodeId: string, patch: Partial<FormLayoutNode>) => void;
}) {
  const title = nodeTitle(node, fields);
  const selectable = node.kind !== "field";
  return (
    <li className="rounded border border-zinc-200 p-3">
      <div className="flex flex-wrap items-center gap-2">
        {selectable ? (
          <button className="underline" type="button" onClick={() => onSelect(node.id)}>
            {title}
            {selectedId === node.id ? " · selected" : ""}
          </button>
        ) : (
          <span>{title}</span>
        )}
        <Button type="button" onClick={() => onMove(node.id, -1)}>
          Move {title} up
        </Button>
        <Button type="button" onClick={() => onMove(node.id, 1)}>
          Move {title} down
        </Button>
        <Button type="button" onClick={() => onRemove(node.id)}>
          Remove {title}
        </Button>
      </div>
      {node.kind === "field" ? (
        <label className="mt-2 flex flex-col gap-1 text-sm">
          Span for {title}
          <select
            className="rounded border border-zinc-300 px-2 py-1"
            value={node.span}
            onChange={(event) =>
              onChange(node.id, { span: Number.parseInt(event.target.value, 10) })
            }
          >
            {Array.from({ length: 12 }, (_, index) => index + 1).map((span) => (
              <option key={span} value={span}>
                {span}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      {node.kind === "columns" ? (
        <label className="mt-2 flex flex-col gap-1 text-sm">
          Columns in {title}
          <select
            className="rounded border border-zinc-300 px-2 py-1"
            value={node.count ?? 1}
            onChange={(event) =>
              onChange(node.id, { count: Number.parseInt(event.target.value, 10) })
            }
          >
            {[1, 2, 3, 4].map((count) => (
              <option key={count} value={count}>
                {count}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      {node.kind === "section" || node.kind === "group" ? (
        <label className="mt-2 flex flex-col gap-1 text-sm">
          {node.kind === "section" ? "Section" : "Group"} label
          <input
            className="rounded border border-zinc-300 px-2 py-1"
            value={node.label ?? ""}
            onChange={(event) => onChange(node.id, { label: event.target.value })}
          />
        </label>
      ) : null}
      {node.kind !== "field" ? (
        <ol className="mt-3 flex flex-col gap-2">
          {node.children.map((child) => (
            <DesignerNode
              key={child.id}
              node={child}
              fields={fields}
              selectedId={selectedId}
              onSelect={onSelect}
              onMove={onMove}
              onRemove={onRemove}
              onChange={onChange}
            />
          ))}
        </ol>
      ) : null}
    </li>
  );
}

export function FormDesigner({
  organizationId,
  applicationId,
  entityId,
  fields,
  draftRevision,
  onDraftRevision,
}: {
  organizationId: string;
  applicationId: string;
  entityId: string;
  fields: EntityField[];
  draftRevision: number;
  onDraftRevision: (revision: number) => void;
}) {
  const [forms, setForms] = useState<EntityForm[]>([]);
  const [formId, setFormId] = useState<string | null>(null);
  const [name, setName] = useState("Request form");
  const [layout, setLayout] = useState<FormLayoutNode[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [fieldId, setFieldId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [previewMode, setPreviewMode] = useState<FormMode>("create");
  const [runtime, setRuntime] = useState<FormRuntimePayload | null>(null);
  const [runtimeStatus, setRuntimeStatus] = useState<string | null>(null);
  const selectedForm = forms.find((form) => form.id === formId) ?? null;
  const placed = useMemo(() => collectPlacedFieldIds(layout), [layout]);
  const unusedFields = fields.filter(
    (field) => field.status !== "archived" && !placed.has(field.id),
  );
  const fieldsById = useMemo(
    () =>
      Object.fromEntries(
        fields.map((field) => [
          field.id,
          {
            id: field.id,
            label: field.label,
            fieldType: field.fieldType,
            required: field.required,
            options: field.options.map((option) => ({ id: option.id, label: option.label })),
          },
        ]),
      ),
    [fields],
  );

  async function refreshForms(nextFormId?: string | null) {
    const listed = await listEntityForms(organizationId, applicationId, entityId);
    setForms(listed.forms);
    onDraftRevision(listed.draftRevision);
    const chosen = nextFormId ?? formId ?? listed.forms[0]?.id ?? null;
    setFormId(chosen);
    const current = listed.forms.find((form) => form.id === chosen);
    if (current) {
      const parsed = parseFormDefinition(current.draftDefinition);
      setLayout(parsed.layout);
    } else {
      setLayout([]);
    }
  }

  useEffect(() => {
    let cancelled = false;
    listEntityForms(organizationId, applicationId, entityId)
      .then((listed) => {
        if (cancelled) {
          return;
        }
        setForms(listed.forms);
        const first = listed.forms[0];
        if (first) {
          setFormId(first.id);
          setLayout(parseFormDefinition(first.draftDefinition).layout);
        }
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(fieldMessage(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [organizationId, applicationId, entityId]);

  useEffect(() => {
    if (!formId) {
      return;
    }
    let cancelled = false;
    getDraftFormRuntime(organizationId, applicationId, entityId, formId, previewMode)
      .then((payload) => {
        if (!cancelled) {
          setRuntime(payload);
        }
      })
      .catch((caught) => {
        if (!cancelled) {
          setRuntime(null);
          setError(fieldMessage(caught));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [organizationId, applicationId, entityId, formId, previewMode, selectedForm?.draftRevision]);

  function insert(node: FormLayoutNode) {
    setError(null);
    setStatus(null);
    try {
      setLayout((current) => insertLayoutNode(current, selectedId, node));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The layout could not be updated.");
    }
  }

  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-lg font-medium">Form layout</h2>
      <p className="text-sm text-zinc-600">
        Sections, groups and columns place stored fields. Columns stack on narrow screens. Saving
        updates the draft form only.
      </p>
      <FormAlert message={error} />
      <FormStatus message={status} />
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={async (event) => {
          event.preventDefault();
          setError(null);
          setStatus(null);
          try {
            const created = await createEntityForm(organizationId, applicationId, entityId, {
              expectedDraftRevision: draftRevision,
              name,
            });
            onDraftRevision(created.draftRevision);
            await refreshForms(created.form.id);
            setStatus("Form created.");
          } catch (caught) {
            setError(fieldMessage(caught));
          }
        }}
      >
        <TextField
          id="new-form-name"
          label="New form name"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit">Create form</Button>
      </form>
      {forms.length === 0 ? <p>No forms yet.</p> : null}
      {forms.length > 0 ? (
        <Select
          id="selected-form"
          label="Selected form"
          value={formId ?? ""}
          options={forms.map((form) => ({ value: form.id, label: form.name }))}
          onChange={(event) => {
            const next = forms.find((form) => form.id === event.target.value);
            setFormId(event.target.value);
            setSelectedId(null);
            if (next) {
              setLayout(parseFormDefinition(next.draftDefinition).layout);
            }
          }}
        />
      ) : null}
      {selectedForm ? (
        <>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              onClick={() =>
                insert({
                  id: newLayoutId(),
                  kind: "section",
                  label: "Section",
                  children: [],
                })
              }
            >
              Add section
            </Button>
            <Button
              type="button"
              onClick={() =>
                insert({
                  id: newLayoutId(),
                  kind: "group",
                  label: "Group",
                  children: [],
                })
              }
            >
              Add group
            </Button>
            <Button
              type="button"
              onClick={() =>
                insert({
                  id: newLayoutId(),
                  kind: "columns",
                  count: 2,
                  children: [],
                })
              }
            >
              Add columns
            </Button>
            <Button type="button" onClick={() => setSelectedId(null)}>
              Insert at form root
            </Button>
          </div>
          <p className="text-sm">
            {selectedId
              ? `Inserting into ${nodeTitle(findLayoutNode(layout, selectedId) ?? { id: selectedId, kind: "section", label: "container", children: [] }, fields)}.`
              : "Inserting at the form root."}
          </p>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
            <Select
              id="insert-field"
              label="Unused field"
              value={fieldId}
              options={[
                { value: "", label: "Choose a field" },
                ...unusedFields.map((field) => ({ value: field.id, label: field.label })),
              ]}
              onChange={(event) => setFieldId(event.target.value)}
            />
            <Button
              type="button"
              onClick={() => {
                if (!fieldId) {
                  setError("Choose a field to insert.");
                  return;
                }
                insert({
                  id: newLayoutId(),
                  kind: "field",
                  fieldId,
                  span:
                    selectedId && findLayoutNode(layout, selectedId)?.kind === "columns" ? 1 : 12,
                });
                setFieldId("");
              }}
            >
              Insert field
            </Button>
          </div>
          {layout.length === 0 ? <p>This form has no layout nodes.</p> : null}
          <ol className="flex flex-col gap-2">
            {layout.map((node) => (
              <DesignerNode
                key={node.id}
                node={node}
                fields={fields}
                selectedId={selectedId}
                onSelect={setSelectedId}
                onMove={(nodeId, direction) =>
                  setLayout((current) => moveLayoutNode(current, nodeId, direction))
                }
                onRemove={(nodeId) => {
                  setLayout((current) => removeLayoutNode(current, nodeId));
                  setSelectedId((current) => (current === nodeId ? null : current));
                }}
                onChange={(nodeId, patch) =>
                  setLayout((current) => updateLayoutNode(current, nodeId, patch))
                }
              />
            ))}
          </ol>
          <Button
            type="button"
            onClick={async () => {
              setError(null);
              setStatus(null);
              try {
                const parsed = parseFormDefinition({
                  ...selectedForm.draftDefinition,
                  layout,
                });
                const saved = await updateEntityFormDraft(
                  organizationId,
                  applicationId,
                  entityId,
                  selectedForm.id,
                  {
                    expectedDraftRevision: selectedForm.draftRevision,
                    definition: parsed,
                  },
                );
                onDraftRevision(saved.draftRevision);
                await refreshForms(selectedForm.id);
                setStatus("Form layout saved.");
              } catch (caught) {
                setError(
                  caught instanceof Error && !(caught as { status?: number }).status
                    ? caught.message
                    : fieldMessage(caught),
                );
              }
            }}
          >
            Save form layout
          </Button>
          <div>
            <h3 className="text-base font-medium">Responsive preview</h3>
            <FormLayout nodes={layout} fieldsById={fieldsById} />
          </div>
          <div className="flex flex-col gap-3">
            <h3 className="text-base font-medium">Mode preview</h3>
            <p className="text-sm text-zinc-600">
              This preview uses server-provided defaults and the saved draft layout. It does not
              create or change live records.
            </p>
            <Select
              id="form-preview-mode"
              label="Form mode"
              value={previewMode}
              options={[
                { value: "create", label: "Create" },
                { value: "edit", label: "Edit" },
                { value: "view", label: "View" },
              ]}
              onChange={(event) => setPreviewMode(event.target.value as FormMode)}
            />
            {runtime ? (
              <FormRuntime
                key={`${runtime.formId}-${runtime.mode}-${runtime.values[runtime.fields[0]?.id ?? ""] ?? ""}`}
                mode={runtime.mode}
                layout={parseFormLayout(runtime.layout)}
                fields={runtime.fields}
                values={runtime.values}
                lookups={runtime.lookups}
                lookupAccess="isolated"
                submitLabel="Check mode preview"
                statusMessage={runtimeStatus}
                onSubmit={() => {
                  setRuntimeStatus("Mode preview is valid. Live records were not changed.");
                }}
              />
            ) : (
              <p role="status">Loading mode preview…</p>
            )}
          </div>
        </>
      ) : null}
    </section>
  );
}
