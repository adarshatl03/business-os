"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { FormRuntime } from "@/components/forms/form-runtime";
import { FormAlert } from "@/components/identity/identity-shell";
import { RecordGrid, type RecordGridColumn } from "@/components/records/record-grid";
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
  getEntitySchema,
  getRecord,
  queryEntityRecords,
  type EntitySchema,
  type RecordQueryItem,
} from "@/lib/record-api";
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

function schemaColumns(schema: EntitySchema): RecordGridColumn[] {
  return schema.fields
    .filter((field) => field.status !== "archived")
    .map((field) => ({ fieldId: field.id, label: field.label }));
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
  const [application, setApplication] = useState<RuntimeApplication | null>(null);
  const [view, setView] = useState<RuntimeView | null>(null);
  const [columns, setColumns] = useState<RecordGridColumn[] | null>(null);
  const [rows, setRows] = useState<RecordQueryItem[] | null>(null);
  const [resolvedEntityId, setResolvedEntityId] = useState<string | null>(entityId ?? null);
  const [error, setError] = useState<string | null>(null);
  const [canCreate, setCanCreate] = useState(false);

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
      let nextColumns: RecordGridColumn[] = [];
      let nextView: RuntimeView | null = null;
      if (viewId) {
        nextView = await getRuntimeView(organizationId, applicationId, viewId);
        nextEntityId = nextView.entityId;
        nextColumns = nextView.columns.map((column) => ({
          fieldId: column.fieldId,
          label: column.label,
        }));
        setCanCreate(nextView.actions.includes("create"));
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
      if (!viewId) {
        const schema = await getEntitySchema(organizationId, nextEntityId);
        nextColumns = schemaColumns(schema);
        setCanCreate(true);
      }
      const query = await queryEntityRecords(organizationId, nextEntityId, {
        filter: nextView?.filter ?? null,
        sort: nextView?.sort ?? [],
        select: nextColumns.map((column) => column.fieldId),
      });
      if (!cancelled) {
        setView(nextView);
        setResolvedEntityId(nextEntityId);
        setColumns(nextColumns);
        setRows(query.items);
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
  }, [organizationId, applicationId, entityId, viewId]);

  return (
    <section className="flex flex-col gap-4">
      <FormAlert message={error} />
      {rows === null && !error ? <p role="status">Loading records…</p> : null}
      {application && resolvedEntityId && columns && rows ? (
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
          {rows.length === 0 ? (
            <p>No records are available.</p>
          ) : (
            <RecordGrid
              columns={columns}
              rows={rows}
              recordHref={(recordId) =>
                recordHref(organizationId, applicationId, resolvedEntityId, recordId, viewId)
              }
            />
          )}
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
