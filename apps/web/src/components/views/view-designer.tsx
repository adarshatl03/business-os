"use client";

import { useEffect, useMemo, useState } from "react";

import { fieldMessage } from "@/components/applications/studio-helpers";
import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { formatRecordCell } from "@/components/records/record-grid";
import { Button, Checkbox, Select, TextField } from "@/components/ui/form-controls";
import {
  createEntityView,
  getDraftViewPreview,
  listEntityViews,
  updateEntityViewDraft,
  type EntityField,
  type EntityView,
  type ViewFormRef,
  type ViewPreview,
} from "@/lib/application-api";
import { syntheticSampleValues } from "@/lib/form-synthetic-samples";
import { IdentityApiError } from "@/lib/identity-api";
import { queryTypeForField, type QueryAstNode, type QueryLiteralType } from "@/lib/query-ast";
import {
  MAX_VIEW_COLUMNS,
  MAX_VIEW_SORT_FIELDS,
  VIEW_ACTIONS,
  parseViewDefinition,
  type ViewDefinition,
} from "@/lib/view-definition";

function draftSnapshot(definition: ViewDefinition): string {
  return JSON.stringify(definition);
}

function confirmDiscardUnsaved(dirty: boolean): boolean {
  if (!dirty) {
    return true;
  }
  return window.confirm("Discard unsaved view changes?");
}

function activeFields(fields: EntityField[]): EntityField[] {
  return fields.filter((field) => field.status !== "archived");
}

function sortableFields(fields: EntityField[]): EntityField[] {
  return activeFields(fields).filter((field) => {
    try {
      const queryType = queryTypeForField(field.fieldType);
      return queryType !== "option_list" && queryType !== "null_only";
    } catch {
      return false;
    }
  });
}

function filterableFields(fields: EntityField[]): EntityField[] {
  return sortableFields(fields);
}

function parseFilterValue(field: EntityField, raw: string): unknown {
  const queryType = queryTypeForField(field.fieldType);
  if (queryType === "integer") {
    const value = Number.parseInt(raw, 10);
    if (!Number.isInteger(value)) {
      throw new Error("Enter a whole number for this filter.");
    }
    return value;
  }
  if (queryType === "boolean") {
    if (raw === "true") {
      return true;
    }
    if (raw === "false") {
      return false;
    }
    throw new Error("Choose true or false for this filter.");
  }
  return raw;
}

function equalityFilter(field: EntityField, raw: string): QueryAstNode {
  const queryType = queryTypeForField(field.fieldType);
  const literalType = (queryType === "option_list" ? "option" : queryType) as QueryLiteralType;
  return {
    op: "eq",
    left: { fieldId: field.id },
    right: { type: literalType, value: parseFilterValue(field, raw) },
  };
}

function readEqualityFilter(filter: QueryAstNode | null): { fieldId: string; value: string } {
  if (
    filter &&
    filter.op === "eq" &&
    filter.left &&
    "fieldId" in filter.left &&
    filter.right &&
    "type" in filter.right
  ) {
    return {
      fieldId: filter.left.fieldId,
      value:
        filter.right.value === null || filter.right.value === undefined
          ? ""
          : String(filter.right.value),
    };
  }
  return { fieldId: "", value: "" };
}

export function ViewDesigner({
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
  const [views, setViews] = useState<EntityView[]>([]);
  const [forms, setForms] = useState<ViewFormRef[]>([]);
  const [viewId, setViewId] = useState<string | null>(null);
  const [name, setName] = useState("Open requests");
  const [definition, setDefinition] = useState<ViewDefinition | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [filterFieldId, setFilterFieldId] = useState("");
  const [filterValue, setFilterValue] = useState("");
  const [columnFieldId, setColumnFieldId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [preview, setPreview] = useState<ViewPreview | null>(null);
  const [saving, setSaving] = useState(false);
  const selected = views.find((view) => view.id === viewId) ?? null;
  const unusedFields = activeFields(fields).filter(
    (field) => !definition?.columns.some((column) => column.fieldId === field.id),
  );
  const dirty = definition !== null && saved !== null && draftSnapshot(definition) !== saved;
  const previewFields = useMemo(() => {
    if (!definition) {
      return [];
    }
    return definition.columns.flatMap((column) => {
      const field = fields.find((item) => item.id === column.fieldId);
      return field
        ? [
            {
              id: field.id,
              label: column.label || field.label,
              fieldType: field.fieldType,
              configuration: field.configuration,
              options: field.options.map((option) => ({ id: option.id, label: option.label })),
            },
          ]
        : [];
    });
  }, [definition, fields]);
  const previewRows = useMemo(() => {
    const first = syntheticSampleValues(previewFields);
    const second = Object.fromEntries(
      previewFields.map((field) => [
        field.id,
        typeof first[field.id] === "string" ? `${first[field.id]} 2` : first[field.id],
      ]),
    );
    return [
      { id: "preview-1", data: first },
      { id: "preview-2", data: second },
    ];
  }, [previewFields]);

  function applyView(view: EntityView) {
    const parsed = parseViewDefinition(view.draftDefinition);
    const equality = readEqualityFilter(parsed.filter);
    setViewId(view.id);
    setDefinition(parsed);
    setSaved(draftSnapshot(parsed));
    setFilterFieldId(equality.fieldId);
    setFilterValue(equality.value);
    setPreview(null);
  }

  async function refresh(nextViewId?: string | null) {
    const listed = await listEntityViews(organizationId, applicationId, entityId);
    setViews(listed.views);
    setForms(listed.forms);
    onDraftRevision(listed.draftRevision);
    const chosen = nextViewId ?? viewId ?? listed.views[0]?.id ?? null;
    const current = listed.views.find((view) => view.id === chosen);
    if (current) {
      applyView(current);
      const loaded = await getDraftViewPreview(organizationId, applicationId, current.id);
      setPreview(loaded);
    } else {
      setViewId(null);
      setDefinition(null);
      setSaved(null);
      setPreview(null);
    }
  }

  useEffect(() => {
    let cancelled = false;
    listEntityViews(organizationId, applicationId, entityId)
      .then(async (listed) => {
        if (cancelled) {
          return;
        }
        setViews(listed.views);
        setForms(listed.forms);
        const first = listed.views[0];
        if (first) {
          applyView(first);
          const loaded = await getDraftViewPreview(organizationId, applicationId, first.id);
          if (!cancelled) {
            setPreview(loaded);
          }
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

  function updateDefinition(next: ViewDefinition) {
    setDefinition(next);
  }

  return (
    <section className="flex flex-col gap-4">
      <h2 className="text-lg font-medium">View designer</h2>
      <p className="text-sm text-zinc-600">
        Configure draft grid views. Preview uses synthetic sample rows and does not read live
        records.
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
            const created = await createEntityView(organizationId, applicationId, entityId, {
              expectedDraftRevision: draftRevision,
              name,
            });
            onDraftRevision(created.draftRevision);
            await refresh(created.view.id);
            setStatus("View created.");
          } catch (caught) {
            setError(fieldMessage(caught));
          }
        }}
      >
        <TextField
          id="new-view-name"
          label="New view name"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit">Create view</Button>
      </form>
      {views.length === 0 ? <p>No views yet.</p> : null}
      {views.length > 0 ? (
        <Select
          id="selected-view"
          label="Selected view"
          value={viewId ?? ""}
          options={views.map((view) => ({ value: view.id, label: view.name }))}
          onChange={async (event) => {
            const nextId = event.target.value;
            if (nextId === viewId) {
              return;
            }
            if (!confirmDiscardUnsaved(dirty)) {
              return;
            }
            const next = views.find((view) => view.id === nextId);
            if (!next) {
              return;
            }
            setError(null);
            setStatus(null);
            try {
              applyView(next);
              const loaded = await getDraftViewPreview(organizationId, applicationId, next.id);
              setPreview(loaded);
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          }}
        />
      ) : null}
      {definition && selected ? (
        <form
          className="flex flex-col gap-4"
          noValidate
          onSubmit={async (event) => {
            event.preventDefault();
            setError(null);
            setStatus(null);
            setSaving(true);
            try {
              const next = { ...definition };
              if (filterFieldId) {
                const field = fields.find((item) => item.id === filterFieldId);
                if (!field) {
                  throw new Error("Choose a filter field.");
                }
                next.filter = equalityFilter(field, filterValue);
              } else {
                next.filter = null;
              }
              const parsed = parseViewDefinition(next);
              const savedView = await updateEntityViewDraft(
                organizationId,
                applicationId,
                selected.id,
                {
                  expectedDraftRevision: selected.draftRevision,
                  definition: parsed,
                },
              );
              onDraftRevision(savedView.draftRevision);
              await refresh(savedView.view.id);
              setStatus("View saved.");
            } catch (caught) {
              setError(
                caught instanceof IdentityApiError || !(caught instanceof Error)
                  ? fieldMessage(caught)
                  : caught.message,
              );
            } finally {
              setSaving(false);
            }
          }}
        >
          <TextField
            id="view-name"
            label="View name"
            value={definition.name}
            onChange={(event) => updateDefinition({ ...definition, name: event.target.value })}
          />
          <fieldset className="flex flex-col gap-2">
            <legend className="text-sm font-medium">Columns</legend>
            {definition.columns.map((column, index) => {
              const field = fields.find((item) => item.id === column.fieldId);
              return (
                <div
                  key={column.fieldId}
                  className="flex flex-col gap-2 rounded border border-zinc-200 p-3"
                >
                  <p className="text-sm">{field?.label ?? "Field"}</p>
                  <TextField
                    id={`view-column-label-${column.fieldId}`}
                    label={`${field?.label ?? "Column"} label`}
                    value={column.label}
                    onChange={(event) => {
                      const columns = definition.columns.map((item) =>
                        item.fieldId === column.fieldId
                          ? { ...item, label: event.target.value }
                          : item,
                      );
                      updateDefinition({ ...definition, columns });
                    }}
                  />
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      onClick={() => {
                        if (index === 0) {
                          return;
                        }
                        const columns = [...definition.columns];
                        const [moved] = columns.splice(index, 1);
                        columns.splice(index - 1, 0, moved);
                        updateDefinition({ ...definition, columns });
                      }}
                    >
                      Move {field?.label ?? "column"} up
                    </Button>
                    <Button
                      type="button"
                      onClick={() => {
                        if (index === definition.columns.length - 1) {
                          return;
                        }
                        const columns = [...definition.columns];
                        const [moved] = columns.splice(index, 1);
                        columns.splice(index + 1, 0, moved);
                        updateDefinition({ ...definition, columns });
                      }}
                    >
                      Move {field?.label ?? "column"} down
                    </Button>
                    <Button
                      type="button"
                      disabled={definition.columns.length === 1}
                      onClick={() => {
                        if (definition.columns.length === 1) {
                          return;
                        }
                        updateDefinition({
                          ...definition,
                          columns: definition.columns.filter(
                            (item) => item.fieldId !== column.fieldId,
                          ),
                          sort: definition.sort.filter((item) => item.fieldId !== column.fieldId),
                        });
                      }}
                    >
                      Remove {field?.label ?? "column"}
                    </Button>
                  </div>
                </div>
              );
            })}
            {unusedFields.length > 0 && definition.columns.length < MAX_VIEW_COLUMNS ? (
              <div className="flex flex-col gap-2">
                <Select
                  id="add-view-column"
                  label="Add column"
                  value={columnFieldId}
                  options={[
                    { value: "", label: "Choose a field" },
                    ...unusedFields.map((field) => ({ value: field.id, label: field.label })),
                  ]}
                  onChange={(event) => setColumnFieldId(event.target.value)}
                />
                <Button
                  type="button"
                  onClick={() => {
                    const field = unusedFields.find((item) => item.id === columnFieldId);
                    if (!field) {
                      return;
                    }
                    updateDefinition({
                      ...definition,
                      columns: [...definition.columns, { fieldId: field.id, label: field.label }],
                    });
                    setColumnFieldId("");
                  }}
                >
                  Add column
                </Button>
              </div>
            ) : null}
          </fieldset>
          <fieldset className="flex flex-col gap-2">
            <legend className="text-sm font-medium">Sort</legend>
            {definition.sort.map((item, index) => (
              <div key={item.fieldId} className="flex flex-wrap gap-2">
                <Select
                  id={`view-sort-field-${index}`}
                  label={`Sort field ${index + 1}`}
                  value={item.fieldId}
                  options={sortableFields(fields).map((field) => ({
                    value: field.id,
                    label: field.label,
                  }))}
                  onChange={(event) => {
                    const sort = definition.sort.map((entry, entryIndex) =>
                      entryIndex === index ? { ...entry, fieldId: event.target.value } : entry,
                    );
                    updateDefinition({ ...definition, sort });
                  }}
                />
                <Select
                  id={`view-sort-direction-${index}`}
                  label={`Sort direction ${index + 1}`}
                  value={item.direction}
                  options={[
                    { value: "asc", label: "Ascending" },
                    { value: "desc", label: "Descending" },
                  ]}
                  onChange={(event) => {
                    const direction: "asc" | "desc" =
                      event.target.value === "desc" ? "desc" : "asc";
                    const sort = definition.sort.map((entry, entryIndex) =>
                      entryIndex === index ? { ...entry, direction } : entry,
                    );
                    updateDefinition({ ...definition, sort });
                  }}
                />
                <Button
                  type="button"
                  onClick={() =>
                    updateDefinition({
                      ...definition,
                      sort: definition.sort.filter((_, entryIndex) => entryIndex !== index),
                    })
                  }
                >
                  Remove sort {index + 1}
                </Button>
              </div>
            ))}
            {definition.sort.length < MAX_VIEW_SORT_FIELDS ? (
              <Button
                type="button"
                onClick={() => {
                  const field = sortableFields(fields).find(
                    (item) => !definition.sort.some((entry) => entry.fieldId === item.id),
                  );
                  if (!field) {
                    return;
                  }
                  updateDefinition({
                    ...definition,
                    sort: [...definition.sort, { fieldId: field.id, direction: "asc" }],
                  });
                }}
              >
                Add sort
              </Button>
            ) : null}
          </fieldset>
          <Select
            id="view-filter-field"
            label="Filter field"
            value={filterFieldId}
            options={[
              { value: "", label: "None" },
              ...filterableFields(fields).map((field) => ({
                value: field.id,
                label: field.label,
              })),
            ]}
            onChange={(event) => setFilterFieldId(event.target.value)}
          />
          {filterFieldId ? (
            <TextField
              id="view-filter-value"
              label="Filter value"
              value={filterValue}
              onChange={(event) => setFilterValue(event.target.value)}
            />
          ) : null}
          <fieldset className="flex flex-col gap-2">
            <legend className="text-sm font-medium">Actions</legend>
            {VIEW_ACTIONS.map((action) => (
              <Checkbox
                key={action}
                id={`view-action-${action}`}
                label={action}
                checked={definition.actions.includes(action)}
                onChange={(event) => {
                  const actions = event.target.checked
                    ? [...definition.actions, action]
                    : definition.actions.filter((item) => item !== action);
                  updateDefinition({
                    ...definition,
                    actions: VIEW_ACTIONS.filter((item) => actions.includes(item)),
                  });
                }}
              />
            ))}
          </fieldset>
          {(["create", "edit", "view"] as const).map((mode) => (
            <Select
              key={mode}
              id={`view-form-${mode}`}
              label={`${mode} form`}
              value={definition.forms[mode] ?? ""}
              options={[
                { value: "", label: "Default form" },
                ...forms.map((form) => ({ value: form.id, label: form.name })),
              ]}
              onChange={(event) =>
                updateDefinition({
                  ...definition,
                  forms: {
                    ...definition.forms,
                    [mode]: event.target.value || null,
                  },
                })
              }
            />
          ))}
          <Button type="submit" disabled={saving}>
            {saving ? "Saving…" : "Save view"}
          </Button>
        </form>
      ) : null}
      {definition && preview && !preview.liveRecords ? (
        <div className="flex flex-col gap-2">
          <h3 className="text-base font-medium">Synthetic preview</h3>
          <p className="text-sm text-zinc-600">
            These sample rows are not live records. Configuration rights do not grant record access.
          </p>
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <caption className="sr-only">Synthetic view preview</caption>
              <thead>
                <tr>
                  {previewFields.map((field) => (
                    <th key={field.id} className="border-b border-zinc-200 px-2 py-2">
                      {field.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {previewRows.map((row) => (
                  <tr key={row.id}>
                    {previewFields.map((field) => (
                      <td key={field.id} className="border-b border-zinc-100 px-2 py-2">
                        {formatRecordCell(row.data[field.id], field)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </section>
  );
}
