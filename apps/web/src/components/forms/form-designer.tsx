"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { fieldMessage } from "@/components/applications/studio-helpers";
import { FormLayout } from "@/components/forms/form-layout";
import { FormRuntime } from "@/components/forms/form-runtime";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, Checkbox, Select, TextField } from "@/components/ui/form-controls";
import {
  createEntityForm,
  getDraftFormRuntime,
  getDraftSelectedFormRuntime,
  getEntityFormSelection,
  listEntityForms,
  updateEntityFormDraft,
  updateEntityFormSelection,
  type EntityField,
  type EntityForm,
  type FormRuntime as FormRuntimePayload,
  type FormSelection,
} from "@/lib/application-api";
import { emptyFormSelection, parseFormSelection } from "@/lib/form-selection";
import {
  FORM_MODES,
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
import { syntheticSampleValues } from "@/lib/form-synthetic-samples";

function nodeTitle(node: FormLayoutNode, fields: EntityField[]): string {
  if (node.kind === "field") {
    return fields.find((field) => field.id === node.fieldId)?.label ?? "Field";
  }
  if (node.kind === "columns") {
    return `${node.count ?? 1}-column row`;
  }
  return node.label ?? node.kind;
}

function draftSnapshot(name: string, modes: FormMode[], layout: FormLayoutNode[]): string {
  return JSON.stringify({ name, modes, layout });
}

function confirmDiscardUnsaved(dirty: boolean): boolean {
  if (!dirty) {
    return true;
  }
  return window.confirm("Discard unsaved form changes?");
}

function ruleKinds(validation: unknown): string[] {
  if (!Array.isArray(validation)) {
    return [];
  }
  return validation.flatMap((rule) =>
    rule && typeof rule === "object" && "kind" in rule && typeof rule.kind === "string"
      ? [rule.kind]
      : [],
  );
}

function DesignerNode({
  node,
  fields,
  selectedId,
  inspectedId,
  onSelect,
  onInspect,
  onMove,
  onRemove,
}: {
  node: FormLayoutNode;
  fields: EntityField[];
  selectedId: string | null;
  inspectedId: string | null;
  onSelect: (nodeId: string) => void;
  onInspect: (nodeId: string) => void;
  onMove: (nodeId: string, direction: -1 | 1) => void;
  onRemove: (nodeId: string) => void;
}) {
  const title = nodeTitle(node, fields);
  const inspected = inspectedId === node.id;
  return (
    <li className="rounded border border-zinc-200 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <button
          className="underline"
          type="button"
          onClick={() => {
            onInspect(node.id);
            if (node.kind !== "field") {
              onSelect(node.id);
            }
          }}
        >
          {title}
          {inspected ? " · selected" : ""}
          {selectedId === node.id ? " · insert target" : ""}
        </button>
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
      {node.kind !== "field" ? (
        <ol className="mt-3 flex flex-col gap-2">
          {node.children.map((child) => (
            <DesignerNode
              key={child.id}
              node={child}
              fields={fields}
              selectedId={selectedId}
              inspectedId={inspectedId}
              onSelect={onSelect}
              onInspect={onInspect}
              onMove={onMove}
              onRemove={onRemove}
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
  const [formName, setFormName] = useState("Request form");
  const [formModes, setFormModes] = useState<FormMode[]>([...FORM_MODES]);
  const [layout, setLayout] = useState<FormLayoutNode[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [inspectedId, setInspectedId] = useState<string | null>(null);
  const [fieldId, setFieldId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [previewMode, setPreviewMode] = useState<FormMode>("create");
  const [runtime, setRuntime] = useState<FormRuntimePayload | null>(null);
  const [runtimeStatus, setRuntimeStatus] = useState<string | null>(null);
  const [syntheticStatus, setSyntheticStatus] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const savingRef = useRef(false);
  const [selection, setSelection] = useState<FormSelection>(emptyFormSelection());
  const [savedForm, setSavedForm] = useState<string | null>(null);
  const [savedSelection, setSavedSelection] = useState<FormSelection>(emptyFormSelection());
  const selectedForm = forms.find((form) => form.id === formId) ?? null;
  const layoutDirty =
    savedForm !== null && draftSnapshot(formName, formModes, layout) !== savedForm;
  const selectionDirty = JSON.stringify(selection) !== JSON.stringify(savedSelection);
  const unsaved = layoutDirty || selectionDirty;
  const inspectedNode = inspectedId ? findLayoutNode(layout, inspectedId) : null;
  const inspectedField =
    inspectedNode?.kind === "field"
      ? (fields.find((field) => field.id === inspectedNode.fieldId) ?? null)
      : null;
  const placed = useMemo(() => collectPlacedFieldIds(layout), [layout]);
  const unusedFields = fields.filter(
    (field) => field.status !== "archived" && !placed.has(field.id),
  );
  const previewFields = fields.filter((field) => placed.has(field.id));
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
  const syntheticValues = useMemo(() => syntheticSampleValues(previewFields), [previewFields]);
  const syntheticRuntimeFields = previewFields.map((field) => ({
    id: field.id,
    label: field.label,
    fieldType: field.fieldType,
    required: field.required,
    readOnly: field.readOnly,
    options: field.options.map((option) => ({ id: option.id, label: option.label })),
    configuration: field.configuration,
    validation: field.validation,
  }));

  function applyDefinition(definition: EntityForm["draftDefinition"]) {
    const parsed = parseFormDefinition(definition);
    setLayout(parsed.layout);
    setFormName(parsed.name);
    setFormModes(parsed.modes);
    setSavedForm(draftSnapshot(parsed.name, parsed.modes, parsed.layout));
    setInspectedId(null);
  }

  function applySelection(next: FormSelection) {
    setSelection(next);
    setSavedSelection(next);
  }

  async function refreshForms(nextFormId?: string | null, preserveSelection = false) {
    const [listed, selected] = await Promise.all([
      listEntityForms(organizationId, applicationId, entityId),
      getEntityFormSelection(organizationId, applicationId, entityId),
    ]);
    setForms(listed.forms);
    if (!preserveSelection) {
      applySelection(parseFormSelection(selected.selection));
    }
    onDraftRevision(listed.draftRevision);
    const chosen = nextFormId ?? formId ?? listed.forms[0]?.id ?? null;
    setFormId(chosen);
    const current = listed.forms.find((form) => form.id === chosen);
    if (current) {
      applyDefinition(current.draftDefinition);
    } else {
      setLayout([]);
    }
  }

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      listEntityForms(organizationId, applicationId, entityId),
      getEntityFormSelection(organizationId, applicationId, entityId),
    ])
      .then(([listed, selected]) => {
        if (cancelled) {
          return;
        }
        setForms(listed.forms);
        applySelection(parseFormSelection(selected.selection));
        const first = listed.forms[0];
        if (first) {
          setFormId(first.id);
          applyDefinition(first.draftDefinition);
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
    function onBeforeUnload(event: BeforeUnloadEvent) {
      if (!unsaved) {
        return;
      }
      event.preventDefault();
      event.returnValue = "";
    }
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
    };
  }, [unsaved]);

  useEffect(() => {
    const boundFormId = selection.actions[previewMode];
    if (!boundFormId && !formId) {
      return;
    }
    let cancelled = false;
    const request = boundFormId
      ? getDraftSelectedFormRuntime(organizationId, applicationId, entityId, previewMode)
      : getDraftFormRuntime(organizationId, applicationId, entityId, formId as string, previewMode);
    request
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
  }, [
    organizationId,
    applicationId,
    entityId,
    formId,
    previewMode,
    selectedForm?.draftRevision,
    selection.actions,
  ]);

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
      {layoutDirty ? <p role="status">You have unsaved form changes.</p> : null}
      {selectionDirty ? <p role="status">You have unsaved form selection changes.</p> : null}
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={async (event) => {
          event.preventDefault();
          setError(null);
          setStatus(null);
          if (!confirmDiscardUnsaved(layoutDirty)) {
            return;
          }
          if (savingRef.current) {
            return;
          }
          savingRef.current = true;
          setSaving(true);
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
          } finally {
            savingRef.current = false;
            setSaving(false);
          }
        }}
      >
        <TextField
          id="new-form-name"
          label="New form name"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : "Create form"}
        </Button>
      </form>
      {forms.length === 0 ? <p>No forms yet.</p> : null}
      {forms.length > 0 ? (
        <Select
          id="selected-form"
          label="Selected form"
          value={formId ?? ""}
          options={forms.map((form) => ({ value: form.id, label: form.name }))}
          onChange={(event) => {
            const nextId = event.target.value;
            if (nextId === formId) {
              return;
            }
            if (!confirmDiscardUnsaved(layoutDirty)) {
              return;
            }
            const next = forms.find((form) => form.id === nextId);
            setFormId(nextId);
            setSelectedId(null);
            if (next) {
              applyDefinition(next.draftDefinition);
            }
          }}
        />
      ) : null}
      {forms.length > 0 ? (
        <form
          className="flex flex-col gap-3"
          noValidate
          onSubmit={async (event) => {
            event.preventDefault();
            setError(null);
            setStatus(null);
            if (savingRef.current) {
              return;
            }
            savingRef.current = true;
            setSaving(true);
            try {
              const saved = await updateEntityFormSelection(
                organizationId,
                applicationId,
                entityId,
                {
                  expectedDraftRevision: draftRevision,
                  selection,
                },
              );
              applySelection(parseFormSelection(saved.selection));
              onDraftRevision(saved.draftRevision);
              setStatus("Form selection saved.");
            } catch (caught) {
              setError(fieldMessage(caught));
            } finally {
              savingRef.current = false;
              setSaving(false);
            }
          }}
        >
          <h3 className="text-base font-medium">Form selection</h3>
          <p className="text-sm text-zinc-600">
            Choose which form opens for create, edit and view. View-specific bindings wait until
            views exist.
          </p>
          {(["create", "edit", "view"] as const).map((mode) => (
            <Select
              key={mode}
              id={`form-selection-${mode}`}
              label={`Form for ${mode}`}
              value={selection.actions[mode] ?? ""}
              options={[
                { value: "", label: "Not selected" },
                ...forms.map((form) => ({ value: form.id, label: form.name })),
              ]}
              onChange={(event) =>
                setSelection((current) => ({
                  ...current,
                  actions: {
                    ...current.actions,
                    [mode]: event.target.value || null,
                  },
                }))
              }
            />
          ))}
          <Button type="submit" disabled={saving}>
            {saving ? "Saving…" : "Save form selection"}
          </Button>
        </form>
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
            <Button
              type="button"
              onClick={() => {
                setSelectedId(null);
                setInspectedId(null);
              }}
            >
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
                inspectedId={inspectedId}
                onSelect={setSelectedId}
                onInspect={setInspectedId}
                onMove={(nodeId, direction) =>
                  setLayout((current) => moveLayoutNode(current, nodeId, direction))
                }
                onRemove={(nodeId) => {
                  setLayout((current) => removeLayoutNode(current, nodeId));
                  setSelectedId((current) => (current === nodeId ? null : current));
                  setInspectedId((current) => (current === nodeId ? null : current));
                }}
              />
            ))}
          </ol>
          <section className="flex flex-col gap-3 rounded border border-zinc-200 p-3">
            <h3 className="text-base font-medium">Properties</h3>
            <p className="text-sm text-zinc-600">
              Form name, modes and layout properties stay on the draft form. Field type, required
              and validation stay on the stored field.
            </p>
            <Button type="button" onClick={() => setInspectedId(null)}>
              Edit form properties
            </Button>
            {inspectedNode ? (
              <>
                <p className="text-sm">
                  Selected {nodeTitle(inspectedNode, fields)} ({inspectedNode.kind}).
                </p>
                {inspectedNode.kind === "section" || inspectedNode.kind === "group" ? (
                  <TextField
                    id="layout-node-label"
                    label={inspectedNode.kind === "section" ? "Section label" : "Group label"}
                    value={inspectedNode.label ?? ""}
                    onChange={(event) =>
                      setLayout((current) =>
                        updateLayoutNode(current, inspectedNode.id, { label: event.target.value }),
                      )
                    }
                  />
                ) : null}
                {inspectedNode.kind === "columns" ? (
                  <Select
                    id="layout-node-columns"
                    label={`Columns in ${nodeTitle(inspectedNode, fields)}`}
                    value={String(inspectedNode.count ?? 1)}
                    options={[1, 2, 3, 4].map((count) => ({
                      value: String(count),
                      label: String(count),
                    }))}
                    onChange={(event) =>
                      setLayout((current) =>
                        updateLayoutNode(current, inspectedNode.id, {
                          count: Number.parseInt(event.target.value, 10),
                        }),
                      )
                    }
                  />
                ) : null}
                {inspectedNode.kind === "field" ? (
                  <>
                    <Select
                      id="layout-node-span"
                      label={`Span for ${nodeTitle(inspectedNode, fields)}`}
                      value={String(inspectedNode.span)}
                      options={Array.from({ length: 12 }, (_, index) => index + 1).map((span) => ({
                        value: String(span),
                        label: String(span),
                      }))}
                      onChange={(event) =>
                        setLayout((current) =>
                          updateLayoutNode(current, inspectedNode.id, {
                            span: Number.parseInt(event.target.value, 10),
                          }),
                        )
                      }
                    />
                    {inspectedField ? (
                      <dl className="grid gap-1 text-sm">
                        <div>
                          <dt className="font-medium">Stored type</dt>
                          <dd>{inspectedField.fieldType}</dd>
                        </div>
                        <div>
                          <dt className="font-medium">Required</dt>
                          <dd>{inspectedField.required ? "Yes" : "No"}</dd>
                        </div>
                        <div>
                          <dt className="font-medium">Read only</dt>
                          <dd>{inspectedField.readOnly ? "Yes" : "No"}</dd>
                        </div>
                        <div>
                          <dt className="font-medium">Field rules</dt>
                          <dd>
                            {ruleKinds(inspectedField.validation).join(", ") ||
                              "None on this field"}
                          </dd>
                        </div>
                      </dl>
                    ) : (
                      <p role="alert">This field is unavailable.</p>
                    )}
                  </>
                ) : null}
              </>
            ) : (
              <>
                <TextField
                  id="form-properties-name"
                  label="Form name"
                  value={formName}
                  onChange={(event) => setFormName(event.target.value)}
                />
                <fieldset className="flex flex-col gap-2">
                  <legend className="text-sm font-medium">Form modes</legend>
                  {FORM_MODES.map((mode) => (
                    <Checkbox
                      key={mode}
                      id={`form-mode-${mode}`}
                      label={`Allow ${mode}`}
                      checked={formModes.includes(mode)}
                      onChange={(event) =>
                        setFormModes((current) =>
                          event.target.checked
                            ? FORM_MODES.filter((item) => current.includes(item) || item === mode)
                            : current.filter((item) => item !== mode),
                        )
                      }
                    />
                  ))}
                </fieldset>
              </>
            )}
          </section>
          <Button
            type="button"
            disabled={saving}
            onClick={async () => {
              setError(null);
              setStatus(null);
              if (savingRef.current) {
                return;
              }
              savingRef.current = true;
              setSaving(true);
              try {
                const parsed = parseFormDefinition({
                  ...selectedForm.draftDefinition,
                  name: formName,
                  modes: formModes,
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
                await refreshForms(selectedForm.id, selectionDirty);
                setStatus("Form layout saved.");
              } catch (caught) {
                setError(
                  caught instanceof Error && !(caught as { status?: number }).status
                    ? caught.message
                    : fieldMessage(caught),
                );
              } finally {
                savingRef.current = false;
                setSaving(false);
              }
            }}
          >
            {saving ? "Saving…" : "Save form layout"}
          </Button>
          <div>
            <h3 className="text-base font-medium">Responsive preview</h3>
            <FormLayout nodes={layout} fieldsById={fieldsById} />
          </div>
          <div className="flex flex-col gap-3">
            <h3 className="text-base font-medium">Synthetic preview</h3>
            <p className="text-sm text-zinc-600">
              This preview uses type-correct sample values and the current draft layout, including
              unsaved property edits. It does not load or change live records.
            </p>
            {previewFields.length === 0 ? (
              <p>Place a field to preview synthetic sample values.</p>
            ) : (
              <FormRuntime
                key={`synthetic-${formId}-${previewFields.map((field) => field.id).join(",")}-${JSON.stringify(syntheticValues)}`}
                mode="create"
                layout={layout}
                fields={syntheticRuntimeFields}
                values={syntheticValues}
                lookupAccess="isolated"
                submitLabel="Check synthetic preview"
                statusMessage={syntheticStatus}
                onSubmit={() => {
                  setSyntheticStatus("Synthetic preview is valid. Live records were not changed.");
                }}
              />
            )}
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
              onChange={(event) => {
                const mode = event.target.value as FormMode;
                const bound = selection.actions[mode];
                if (bound && bound !== formId) {
                  if (!confirmDiscardUnsaved(layoutDirty)) {
                    return;
                  }
                  const next = forms.find((form) => form.id === bound);
                  setFormId(bound);
                  if (next) {
                    applyDefinition(next.draftDefinition);
                  }
                }
                setPreviewMode(mode);
              }}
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
