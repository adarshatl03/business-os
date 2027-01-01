"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { FormRuntime } from "@/components/forms/form-runtime";
import { FormAlert } from "@/components/identity/identity-shell";
import { RecordListControls } from "@/components/records/record-list-controls";
import { SavedFilterControls } from "@/components/records/saved-filter-controls";
import {
  MAX_BULK_SELECTION,
  RecordGrid,
  type RecordGridColumn,
} from "@/components/records/record-grid";
import {
  getPublishedFormRuntime,
  getPublishedSelectedFormRuntime,
  getRuntimeApplication,
  getRuntimeView,
  type FormRuntime as FormRuntimePayload,
  type RuntimeApplication,
  type RuntimeView,
} from "@/lib/application-api";
import type { FormLayoutNode } from "@/lib/form-definition";
import { IdentityApiError } from "@/lib/identity-api";
import { switchOrganization } from "@/lib/organization-api";
import {
  bulkDeleteRecords,
  createRecordExport,
  createSavedFilter,
  deleteRecord,
  deleteSavedFilter,
  downloadRecordExport,
  getEntitySchema,
  getRecord,
  getSavedFilter,
  listSavedFilters,
  queryEntityRecords,
  type EntitySchema,
  type EntitySchemaField,
  type RecordExportRequest,
  type RecordQueryItem,
  type RecordQueryRequest,
  type SavedFilter,
} from "@/lib/record-api";
import {
  emptyRecordListQuery,
  hasRecordListOverrides,
  isSortableField,
  normalizeColumnIds,
  parseRecordListQuery,
  recordListHref,
  resolveQueryFilter,
  resolveQuerySort,
  resolveVisibleColumnIds,
  serializeRecordListQuery,
  type QueryableField,
  type RecordListQueryState,
} from "@/lib/record-list-query";
import {
  nextCreateAttempt,
  submitRecordCreate,
  submitRecordUpdate,
  type RecordCreateAttempt,
} from "@/lib/record-submit";

function screenMessage(error: unknown): {
  message: string;
  kind: "forbidden" | "missing" | "error";
} {
  if (error instanceof IdentityApiError) {
    if (error.status === 403) {
      return { message: "You cannot view these records.", kind: "forbidden" };
    }
    if (error.status === 404) {
      return { message: "This record screen is not available.", kind: "missing" };
    }
    const incompatible = error.fields.find((field) =>
      field.message.includes("incompatible with the current schema"),
    );
    if (incompatible) {
      return { message: incompatible.message, kind: "error" };
    }
    return { message: error.message, kind: "error" };
  }
  return { message: "The request could not be completed.", kind: "error" };
}

function listHref(
  organizationId: string,
  applicationId: string,
  entityId: string,
  viewId?: string,
) {
  if (viewId) {
    return `/organizations/${organizationId}/apps/${applicationId}/views/${viewId}`;
  }
  return `/organizations/${organizationId}/apps/${applicationId}/entities/${entityId}`;
}

function recordHref(
  organizationId: string,
  applicationId: string,
  entityId: string,
  recordId: string,
  viewId?: string,
  mode?: "edit",
) {
  const base = viewId
    ? `/organizations/${organizationId}/apps/${applicationId}/views/${viewId}/records/${recordId}`
    : `/organizations/${organizationId}/apps/${applicationId}/entities/${entityId}/records/${recordId}`;
  return mode === "edit" ? `${base}/edit` : base;
}

function createHref(
  organizationId: string,
  applicationId: string,
  entityId: string,
  viewId?: string,
) {
  if (viewId) {
    return `/organizations/${organizationId}/apps/${applicationId}/views/${viewId}/records/new`;
  }
  return `/organizations/${organizationId}/apps/${applicationId}/entities/${entityId}/records/new`;
}

function fieldFormat(field: QueryableField | EntitySchemaField | undefined) {
  if (!field) {
    return undefined;
  }
  return {
    fieldType: field.fieldType,
    configuration: field.configuration,
    options: field.options,
  };
}

function schemaColumns(schema: EntitySchema): RecordGridColumn[] {
  return schema.fields
    .filter((field) => field.status !== "archived")
    .map((field) => ({
      fieldId: field.id,
      label: field.label,
      sortable: isSortableField({ id: field.id, fieldType: field.fieldType, status: field.status }),
      field: fieldFormat(field),
    }));
}

function queryableFields(schema: EntitySchema): QueryableField[] {
  return schema.fields
    .filter((field) => field.status !== "archived")
    .map((field: EntitySchemaField) => ({
      id: field.id,
      fieldType: field.fieldType,
      label: field.label,
      status: field.status,
      configuration: field.configuration,
      options: field.options,
    }));
}

function viewColumns(view: RuntimeView, fields: QueryableField[]): RecordGridColumn[] {
  return view.columns.map((column) => {
    const field = fields.find((item) => item.id === column.fieldId);
    return {
      fieldId: column.fieldId,
      label: column.label,
      sortable: field ? isSortableField(field) : false,
      field: fieldFormat(field),
    };
  });
}

function visibleColumns(columns: RecordGridColumn[], columnIds: string[]): RecordGridColumn[] {
  return resolveVisibleColumnIds(
    columns.map((column) => column.fieldId),
    columnIds,
  )
    .map((fieldId) => columns.find((column) => column.fieldId === fieldId))
    .filter((column): column is RecordGridColumn => Boolean(column));
}

export function RecordListScreen({
  organizationId,
  applicationId,
  entityId,
  viewId,
}: {
  organizationId: string;
  applicationId: string;
  entityId?: string;
  viewId?: string;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const search = searchParams.toString();
  const listQuery = useMemo(() => parseRecordListQuery(new URLSearchParams(search)), [search]);
  const [application, setApplication] = useState<RuntimeApplication | null>(null);
  const [view, setView] = useState<RuntimeView | null>(null);
  const [fields, setFields] = useState<QueryableField[] | null>(null);
  const [availableColumns, setAvailableColumns] = useState<RecordGridColumn[] | null>(null);
  const [columns, setColumns] = useState<RecordGridColumn[] | null>(null);
  const [rows, setRows] = useState<RecordQueryItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [resolvedEntityId, setResolvedEntityId] = useState<string | null>(entityId ?? null);
  const [error, setError] = useState<string | null>(null);
  const [filterError, setFilterError] = useState<string | null>(null);
  const [columnError, setColumnError] = useState<string | null>(null);
  const [canCreate, setCanCreate] = useState(false);
  const [canEdit, setCanEdit] = useState(false);
  const [canDelete, setCanDelete] = useState(false);
  const [canExport, setCanExport] = useState(false);
  const [exportQuery, setExportQuery] = useState<RecordQueryRequest | null>(null);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [savedFilters, setSavedFilters] = useState<SavedFilter[]>([]);
  const [savedFilterName, setSavedFilterName] = useState("");
  const [savedFilterError, setSavedFilterError] = useState<string | null>(null);
  const queryKey = serializeRecordListQuery(listQuery).toString();
  const [editedDraft, setEditedDraft] = useState<{
    key: string;
    value: RecordListQueryState;
  } | null>(null);
  const draft = editedDraft?.key === queryKey ? editedDraft.value : listQuery;

  function setDraft(next: RecordListQueryState) {
    setEditedDraft({ key: queryKey, value: next });
  }

  useEffect(() => {
    let cancelled = false;
    async function load() {
      await switchOrganization(organizationId);
      const runtime = await getRuntimeApplication(organizationId, applicationId);
      if (cancelled) {
        return;
      }
      setApplication(runtime);
      let nextEntityId = entityId ?? null;
      let nextView: RuntimeView | null = null;
      if (viewId) {
        nextView = await getRuntimeView(organizationId, applicationId, viewId);
        nextEntityId = nextView.entityId;
        setCanCreate(nextView.actions.includes("create"));
        setCanEdit(nextView.actions.includes("edit"));
        setCanDelete(nextView.actions.includes("delete"));
        setCanExport(nextView.actions.includes("export"));
      }
      if (!nextEntityId) {
        throw new IdentityApiError(404, null);
      }
      const inNavigation = runtime.navigation.some((item) =>
        viewId ? item.viewId === viewId : item.entityId === nextEntityId,
      );
      if (!inNavigation) {
        throw new IdentityApiError(404, null);
      }
      const schema = await getEntitySchema(organizationId, nextEntityId);
      if (!viewId) {
        setCanExport(Boolean(schema.canExport));
      }
      const listedFilters = await listSavedFilters(organizationId, nextEntityId);
      const nextFields = queryableFields(schema);
      const nextAvailable = nextView ? viewColumns(nextView, nextFields) : schemaColumns(schema);
      let queryFilter: unknown = null;
      let querySearch: string | null = listQuery.search || null;
      let querySort = resolveQuerySort(listQuery, nextView?.sort ?? [], nextFields);
      let queryPageSize = listQuery.pageSize;
      let requestedColumns = listQuery.columnIds;
      if (listQuery.savedFilterId) {
        try {
          const loaded = await getSavedFilter(organizationId, listQuery.savedFilterId);
          if (loaded.savedFilter.entityId !== nextEntityId) {
            throw new IdentityApiError(404, null);
          }
          const savedQuery = loaded.savedFilter.query;
          queryFilter = savedQuery.filter ?? null;
          querySearch = typeof savedQuery.search === "string" ? savedQuery.search : null;
          querySort = Array.isArray(savedQuery.sort)
            ? (savedQuery.sort as Array<{ fieldId: string; direction: "asc" | "desc" }>)
            : [];
          if (typeof savedQuery.pageSize === "number") {
            queryPageSize = savedQuery.pageSize;
          }
          if (requestedColumns.length === 0 && Array.isArray(savedQuery.select)) {
            requestedColumns = savedQuery.select.filter(
              (fieldId): fieldId is string => typeof fieldId === "string",
            );
          }
        } catch (caught) {
          if (!cancelled) {
            setView(nextView);
            setResolvedEntityId(nextEntityId);
            setFields(nextFields);
            setAvailableColumns(nextAvailable);
            setColumns(visibleColumns(nextAvailable, listQuery.columnIds));
            setSavedFilters(listedFilters.items);
            setRows([]);
            setTotal(0);
            setHasMore(false);
            setNextCursor(null);
            setFilterError(null);
            setError(screenMessage(caught).message);
          }
          return;
        }
      } else {
        const resolvedFilter = resolveQueryFilter(listQuery, nextView?.filter ?? null, nextFields);
        if (resolvedFilter.error && (listQuery.filterFieldId || listQuery.filterValue)) {
          if (!cancelled) {
            setView(nextView);
            setResolvedEntityId(nextEntityId);
            setFields(nextFields);
            setAvailableColumns(nextAvailable);
            setColumns(visibleColumns(nextAvailable, listQuery.columnIds));
            setSavedFilters(listedFilters.items);
            setRows([]);
            setTotal(0);
            setHasMore(false);
            setNextCursor(null);
            setFilterError(resolvedFilter.error);
            setError(null);
          }
          return;
        }
        queryFilter = resolvedFilter.filter;
      }
      const nextColumns = visibleColumns(nextAvailable, requestedColumns);
      if (!viewId) {
        setCanCreate(true);
        setCanEdit(true);
        setCanDelete(false);
      }
      const queryPayload = {
        filter: queryFilter,
        search: querySearch,
        sort: querySort,
        select: nextColumns.map((column) => column.fieldId),
        pageSize: queryPageSize,
        cursor: listQuery.cursor || null,
        relationshipDepth: 1,
      };
      const query = await queryEntityRecords(organizationId, nextEntityId, queryPayload);
      if (!cancelled) {
        setView(nextView);
        setResolvedEntityId(nextEntityId);
        setFields(nextFields);
        setAvailableColumns(nextAvailable);
        setColumns(nextColumns);
        setSavedFilters(listedFilters.items);
        setExportQuery({
          filter: queryFilter,
          search: querySearch,
          sort: querySort,
          select: nextColumns.map((column) => column.fieldId),
        });
        setRows(query.items);
        setTotal(query.total);
        setHasMore(query.hasMore);
        setNextCursor(query.nextCursor);
        setSelectedIds((current) => {
          const remaining = new Set(query.items.map((item) => item.id));
          return current.filter((id) => remaining.has(id));
        });
        setFilterError(null);
        setSavedFilterError(null);
        setError(null);
      }
    }
    load().catch((caught) => {
      if (!cancelled) {
        setError(screenMessage(caught).message);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [organizationId, applicationId, entityId, viewId, listQuery, reloadKey]);

  function navigate(next: RecordListQueryState) {
    router.replace(recordListHref(pathname, next));
  }

  async function runExport(payload: RecordExportRequest) {
    if (!resolvedEntityId) {
      return;
    }
    setExporting(true);
    setExportMessage(null);
    try {
      const artifact = await createRecordExport(organizationId, resolvedEntityId, payload);
      const blob = await downloadRecordExport(organizationId, artifact.id);
      const href = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = href;
      link.download = "records.csv";
      link.click();
      URL.revokeObjectURL(href);
      setExportMessage(
        `Exported ${artifact.rowCount} ${artifact.rowCount === 1 ? "record" : "records"}.`,
      );
    } catch (caught) {
      if (caught instanceof IdentityApiError && caught.status === 403) {
        setExportMessage("You cannot export these records.");
      } else {
        setExportMessage(screenMessage(caught).message);
      }
    } finally {
      setExporting(false);
    }
  }

  return (
    <section className="flex flex-col gap-4">
      <FormAlert message={error} />
      {rows === null && !error ? <p role="status">Loading records…</p> : null}
      {application && resolvedEntityId && columns && availableColumns && fields && rows ? (
        <>
          <div className="flex flex-wrap items-center gap-4">
            <h3 className="text-xl font-semibold">{view?.name ?? "Records"}</h3>
            {canCreate ? (
              <Link
                className="underline"
                href={createHref(organizationId, applicationId, resolvedEntityId, viewId)}
              >
                Create record
              </Link>
            ) : null}
          </div>
          <RecordListControls
            fields={fields}
            availableColumns={availableColumns}
            draft={draft}
            filterError={filterError}
            columnError={columnError}
            onDraftChange={setDraft}
            onApply={() => {
              const resolved = resolveQueryFilter(draft, view?.filter ?? null, fields);
              if (resolved.error) {
                setFilterError(resolved.error);
                return;
              }
              if (draft.columnIds.length === 0 && availableColumns.length === 0) {
                setColumnError("Choose at least one column.");
                return;
              }
              if (draft.columnIds.length === 0) {
                setFilterError(null);
                setColumnError(null);
                navigate({
                  ...draft,
                  search: draft.search.trim(),
                  cursor: "",
                  columnIds: [],
                  savedFilterId: "",
                });
                return;
              }
              const availableIds = availableColumns.map((column) => column.fieldId);
              const visibleIds = resolveVisibleColumnIds(availableIds, draft.columnIds);
              if (visibleIds.length === 0) {
                setColumnError("Choose at least one column.");
                return;
              }
              setFilterError(null);
              setColumnError(null);
              navigate({
                ...draft,
                search: draft.search.trim(),
                cursor: "",
                columnIds: normalizeColumnIds(availableIds, visibleIds),
                savedFilterId: "",
              });
            }}
            onReset={() => {
              setFilterError(null);
              setColumnError(null);
              setSavedFilterError(null);
              setEditedDraft(null);
              navigate(emptyRecordListQuery());
            }}
          />
          <SavedFilterControls
            filters={savedFilters}
            selectedId={listQuery.savedFilterId}
            name={savedFilterName}
            nameError={savedFilterError}
            onNameChange={setSavedFilterName}
            onSave={() => {
              const name = savedFilterName.trim();
              if (!name) {
                setSavedFilterError("Enter a saved filter name.");
                return;
              }
              const resolved = resolveQueryFilter(listQuery, view?.filter ?? null, fields);
              if (!listQuery.savedFilterId && resolved.error) {
                setSavedFilterError(resolved.error);
                return;
              }
              const activeFilter = savedFilters.find((item) => item.id === listQuery.savedFilterId);
              const query = listQuery.savedFilterId
                ? activeFilter?.query
                : {
                    filter: resolved.filter,
                    search: listQuery.search || null,
                    sort: resolveQuerySort(listQuery, view?.sort ?? [], fields),
                    select: columns.map((column) => column.fieldId),
                    pageSize: listQuery.pageSize,
                  };
              if (!query) {
                setSavedFilterError("This saved filter is not available.");
                return;
              }
              setSavedFilterError(null);
              void createSavedFilter(organizationId, resolvedEntityId, { name, query })
                .then((created) => {
                  setSavedFilterName("");
                  setReloadKey((value) => value + 1);
                  navigate({
                    ...emptyRecordListQuery(),
                    columnIds: listQuery.columnIds,
                    pageSize: listQuery.pageSize,
                    savedFilterId: created.savedFilter.id,
                  });
                })
                .catch((caught) => {
                  setSavedFilterError(screenMessage(caught).message);
                });
            }}
            onApply={(filterId) => {
              setSavedFilterError(null);
              navigate({
                ...emptyRecordListQuery(),
                columnIds: listQuery.columnIds,
                pageSize: listQuery.pageSize,
                savedFilterId: filterId,
              });
            }}
            onDelete={() => {
              if (!listQuery.savedFilterId) {
                return;
              }
              void deleteSavedFilter(organizationId, listQuery.savedFilterId)
                .then(() => {
                  setReloadKey((value) => value + 1);
                  navigate({
                    ...emptyRecordListQuery(),
                    columnIds: listQuery.columnIds,
                    pageSize: listQuery.pageSize,
                  });
                })
                .catch((caught) => {
                  setSavedFilterError(screenMessage(caught).message);
                });
            }}
          />
          <p className="text-sm">
            {total} authorized {total === 1 ? "record" : "records"}
          </p>
          {bulkMessage ? <p role="status">{bulkMessage}</p> : null}
          {exportMessage ? <p role="status">{exportMessage}</p> : null}
          {canExport ? (
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                className="rounded border border-zinc-300 px-4 py-2 text-sm"
                disabled={exporting || selectedIds.length === 0}
                onClick={() => {
                  void runExport({ mode: "selected", recordIds: selectedIds });
                }}
              >
                Export selected
              </button>
              <button
                type="button"
                className="rounded border border-zinc-300 px-4 py-2 text-sm"
                disabled={exporting}
                onClick={() => {
                  void runExport({
                    mode: "filtered",
                    query: exportQuery ?? {},
                  });
                }}
              >
                Export matching records
              </button>
              <button
                type="button"
                className="rounded border border-zinc-300 px-4 py-2 text-sm"
                disabled={exporting}
                onClick={() => {
                  void runExport({ mode: "all" });
                }}
              >
                Export all permitted records
              </button>
            </div>
          ) : null}
          {(canDelete || canExport) && selectedIds.length > 0 ? (
            <div className="flex flex-wrap items-center gap-3">
              <p className="text-sm">
                {selectedIds.length} selected {selectedIds.length === 1 ? "record" : "records"}
              </p>
              {canDelete ? (
                <button
                  type="button"
                  className="rounded border border-zinc-300 px-4 py-2 text-sm"
                  onClick={() => {
                    const selected = rows.filter((row) => selectedIds.includes(row.id));
                    if (selected.length > MAX_BULK_SELECTION) {
                      setBulkMessage("Bulk operations are limited to 50 records.");
                      return;
                    }
                    void bulkDeleteRecords(
                      organizationId,
                      resolvedEntityId,
                      selected.map((row) => ({ id: row.id, recordVersion: row.recordVersion })),
                    )
                      .then((result) => {
                        setBulkMessage(
                          `Deleted ${result.succeeded} ${
                            result.succeeded === 1 ? "record" : "records"
                          }. ${result.failed} could not be deleted.`,
                        );
                        setReloadKey((value) => value + 1);
                      })
                      .catch((caught) => {
                        setError(screenMessage(caught).message);
                      });
                  }}
                >
                  Delete selected
                </button>
              ) : null}
            </div>
          ) : null}
          {rows.length === 0 ? (
            <p>
              {hasRecordListOverrides(listQuery)
                ? "No records match this query."
                : "No records are available."}
            </p>
          ) : (
            <RecordGrid
              columns={columns}
              rows={rows}
              sortFieldId={listQuery.sortFieldId || view?.sort[0]?.fieldId}
              sortDirection={
                listQuery.sortFieldId ? listQuery.sortDirection : view?.sort[0]?.direction
              }
              onSort={(fieldId) => {
                const currentDirection =
                  listQuery.sortFieldId === fieldId
                    ? listQuery.sortDirection
                    : view?.sort[0]?.fieldId === fieldId
                      ? view.sort[0].direction
                      : "asc";
                const nextDirection =
                  (listQuery.sortFieldId === fieldId || view?.sort[0]?.fieldId === fieldId) &&
                  currentDirection === "asc"
                    ? "desc"
                    : "asc";
                navigate({
                  ...listQuery,
                  sortFieldId: fieldId,
                  sortDirection: nextDirection,
                  cursor: "",
                  columnIds: listQuery.columnIds,
                  savedFilterId: "",
                });
              }}
              recordHref={(recordId) =>
                recordHref(organizationId, applicationId, resolvedEntityId, recordId, viewId)
              }
              editHref={
                canEdit
                  ? (recordId) =>
                      recordHref(
                        organizationId,
                        applicationId,
                        resolvedEntityId,
                        recordId,
                        viewId,
                        "edit",
                      )
                  : undefined
              }
              selectedIds={canDelete || canExport ? selectedIds : undefined}
              onToggleSelect={
                canDelete || canExport
                  ? (recordId) => {
                      setSelectedIds((current) => {
                        if (current.includes(recordId)) {
                          return current.filter((id) => id !== recordId);
                        }
                        if (current.length >= MAX_BULK_SELECTION) {
                          setBulkMessage("Bulk operations are limited to 50 records.");
                          return current;
                        }
                        return [...current, recordId];
                      });
                    }
                  : undefined
              }
              onToggleSelectAll={
                canDelete || canExport
                  ? () => {
                      const pageIds = rows.map((row) => row.id).slice(0, MAX_BULK_SELECTION);
                      setSelectedIds((current) =>
                        pageIds.every((id) => current.includes(id)) ? [] : pageIds,
                      );
                    }
                  : undefined
              }
              onDelete={
                canDelete
                  ? (recordId) => {
                      const row = rows.find((item) => item.id === recordId);
                      if (!row) {
                        return;
                      }
                      void deleteRecord(organizationId, recordId, row.recordVersion)
                        .then(() => {
                          setBulkMessage("Deleted 1 record. 0 could not be deleted.");
                          setReloadKey((value) => value + 1);
                        })
                        .catch((caught) => {
                          setError(screenMessage(caught).message);
                        });
                    }
                  : undefined
              }
            />
          )}
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              className="rounded border border-zinc-300 px-4 py-2 text-sm disabled:opacity-50"
              disabled={!listQuery.cursor}
              onClick={() => navigate({ ...listQuery, cursor: "" })}
            >
              Previous
            </button>
            <button
              type="button"
              className="rounded border border-zinc-300 px-4 py-2 text-sm disabled:opacity-50"
              disabled={!hasMore || !nextCursor}
              onClick={() => {
                if (nextCursor) {
                  navigate({ ...listQuery, cursor: nextCursor });
                }
              }}
            >
              Next
            </button>
          </div>
        </>
      ) : null}
    </section>
  );
}

export function RecordFormScreen({
  organizationId,
  applicationId,
  entityId,
  viewId,
  recordId,
  mode,
}: {
  organizationId: string;
  applicationId: string;
  entityId?: string;
  viewId?: string;
  recordId?: string;
  mode: "create" | "edit" | "view";
}) {
  const router = useRouter();
  const [runtime, setRuntime] = useState<FormRuntimePayload | null>(null);
  const [resolvedEntityId, setResolvedEntityId] = useState<string | null>(entityId ?? null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const createAttempt = useRef<RecordCreateAttempt | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      await switchOrganization(organizationId);
      const application = await getRuntimeApplication(organizationId, applicationId);
      let nextEntityId = entityId ?? null;
      let selectedFormId: string | null = null;
      if (viewId) {
        const view = await getRuntimeView(organizationId, applicationId, viewId);
        nextEntityId = view.entityId;
        selectedFormId = view.forms[mode];
      }
      if (!nextEntityId) {
        throw new IdentityApiError(404, null);
      }
      const inNavigation = application.navigation.some((item) =>
        viewId ? item.viewId === viewId : item.entityId === nextEntityId,
      );
      if (!inNavigation) {
        throw new IdentityApiError(404, null);
      }
      if (recordId) {
        const loaded = await getRecord(organizationId, recordId);
        if (loaded.record.entityId !== nextEntityId) {
          throw new IdentityApiError(404, null);
        }
      }
      const payload = selectedFormId
        ? await getPublishedFormRuntime(
            organizationId,
            nextEntityId,
            selectedFormId,
            mode,
            recordId,
          )
        : await getPublishedSelectedFormRuntime(organizationId, nextEntityId, mode, {
            recordId,
            viewId,
          });
      if (!cancelled) {
        setResolvedEntityId(nextEntityId);
        setRuntime(payload);
      }
    }
    load().catch((caught) => {
      if (!cancelled) {
        setError(screenMessage(caught).message);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [organizationId, applicationId, entityId, viewId, recordId, mode, reloadKey]);

  return (
    <section className="flex flex-col gap-4">
      <p className="text-sm">
        {resolvedEntityId ? (
          <Link
            className="underline"
            href={listHref(organizationId, applicationId, resolvedEntityId, viewId)}
          >
            Back to records
          </Link>
        ) : null}
      </p>
      <FormAlert message={error} />
      {runtime === null && !error ? <p role="status">Loading form…</p> : null}
      {runtime && resolvedEntityId ? (
        <>
          {mode === "view" && recordId ? (
            <p>
              <Link
                className="underline"
                href={recordHref(
                  organizationId,
                  applicationId,
                  resolvedEntityId,
                  recordId,
                  viewId,
                  "edit",
                )}
              >
                Edit record
              </Link>
            </p>
          ) : null}
          <FormRuntime
            mode={mode}
            layout={runtime.layout as FormLayoutNode[]}
            fields={runtime.fields}
            values={runtime.values}
            submitLabel={mode === "create" ? "Create record" : "Save record"}
            organizationId={organizationId}
            lookupAccess="search"
            lookups={runtime.lookups}
            onReload={() => setReloadKey((value) => value + 1)}
            onSubmit={async (values) => {
              if (!runtime.schemaVersionId) {
                throw new IdentityApiError(400, null);
              }
              if (mode === "create") {
                const attempt = nextCreateAttempt(createAttempt.current, values);
                createAttempt.current = attempt;
                const created = await submitRecordCreate({
                  organizationId,
                  entityId: resolvedEntityId,
                  schemaVersionId: runtime.schemaVersionId,
                  data: values,
                  attempt,
                });
                router.push(
                  recordHref(organizationId, applicationId, resolvedEntityId, created.id, viewId),
                );
                return;
              }
              if (!recordId || runtime.recordVersion === null) {
                throw new IdentityApiError(400, null);
              }
              await submitRecordUpdate({
                organizationId,
                recordId,
                schemaVersionId: runtime.schemaVersionId,
                expectedRecordVersion: runtime.recordVersion,
                changes: values,
              });
              router.push(
                recordHref(organizationId, applicationId, resolvedEntityId, recordId, viewId),
              );
            }}
          />
        </>
      ) : null}
    </section>
  );
}
