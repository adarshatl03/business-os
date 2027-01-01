import { IdentityApiError, type ApiErrorBody } from "@/lib/identity-api";

export type EntityRecord = {
  id: string;
  organizationId: string;
  entityId: string;
  schemaVersionId: string;
  recordVersion: number;
  data: Record<string, unknown>;
  lookups: Record<string, unknown>;
  createdById: string | null;
  updatedById: string | null;
  createdAt: string;
  updatedAt: string;
};

async function parseError(response: Response): Promise<IdentityApiError> {
  try {
    const body = (await response.json()) as ApiErrorBody;
    return new IdentityApiError(response.status, body);
  } catch {
    return new IdentityApiError(response.status, null);
  }
}

async function getCsrfToken(): Promise<string> {
  const response = await fetch("/api/v1/auth/csrf", {
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  const body = (await response.json()) as { csrfToken: string };
  return body.csrfToken;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  return (await response.json()) as T;
}

async function sendJson<T>(
  method: "POST" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  const csrfToken = await getCsrfToken();
  const headers: Record<string, string> = {
    Accept: "application/json",
    "X-CSRFToken": csrfToken,
    ...extraHeaders,
  };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, {
    method,
    credentials: "include",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  return (await response.json()) as T;
}

export function newRecordCreateIdempotencyKey(): string {
  return crypto.randomUUID();
}

export function recordEtag(recordVersion: number): string {
  return `"record-${recordVersion}"`;
}

export type EntitySchemaField = {
  id: string;
  alias?: string;
  label: string;
  fieldType: string;
  status?: string;
  searchable?: boolean;
  configuration?: Record<string, unknown>;
  options?: Array<{ id: string; label: string }>;
};

export type EntitySchema = {
  entityId: string;
  schemaVersionId: string;
  current: boolean;
  formatVersion: number;
  fields: EntitySchemaField[];
  canExport?: boolean;
};

export type RecordLookupDisplay = {
  id: string;
  label: string | null;
  missing: boolean;
};

export type RecordQueryItem = {
  id: string;
  recordVersion: number;
  schemaVersionId: string;
  data: Record<string, unknown>;
  lookups?: Record<string, RecordLookupDisplay>;
};

export type RecordQueryResult = {
  items: RecordQueryItem[];
  total: number;
  pageSize: number;
  hasMore: boolean;
  nextCursor: string | null;
  requestId: string;
};

export type RecordQueryRequest = {
  filter?: unknown;
  search?: string | null;
  sort?: Array<{ fieldId: string; direction: "asc" | "desc" }>;
  select?: string[];
  pageSize?: number;
  cursor?: string | null;
  relationshipDepth?: number;
};

export function getRecord(organizationId: string, recordId: string) {
  return getJson<{ record: EntityRecord; requestId: string }>(
    `/api/v1/organizations/${organizationId}/records/${recordId}`,
  );
}

export function getEntitySchema(organizationId: string, entityId: string) {
  return getJson<EntitySchema>(
    `/api/v1/organizations/${organizationId}/entities/${entityId}/schema`,
  );
}

export function queryEntityRecords(
  organizationId: string,
  entityId: string,
  payload: RecordQueryRequest,
) {
  return sendJson<RecordQueryResult>(
    "POST",
    `/api/v1/organizations/${organizationId}/entities/${entityId}/records/query`,
    payload,
  );
}

export function createEntityRecord(
  organizationId: string,
  entityId: string,
  payload: { schemaVersionId: string; data: Record<string, unknown>; idempotencyKey: string },
) {
  return sendJson<{ record: EntityRecord; requestId: string }>(
    "POST",
    `/api/v1/organizations/${organizationId}/entities/${entityId}/records`,
    { schemaVersionId: payload.schemaVersionId, data: payload.data },
    { "Idempotency-Key": payload.idempotencyKey },
  );
}

export type RecordBulkDeleteResult = {
  requested: number;
  succeeded: number;
  failed: number;
  results: Array<{
    id: string;
    status: string;
    code?: string;
    message?: string;
  }>;
  requestId: string;
};

export async function deleteRecord(
  organizationId: string,
  recordId: string,
  expectedRecordVersion: number,
) {
  return sendJson<{ record: EntityRecord; requestId: string }>(
    "DELETE",
    `/api/v1/organizations/${organizationId}/records/${recordId}`,
    { expectedRecordVersion },
    { "If-Match": recordEtag(expectedRecordVersion) },
  );
}

export function bulkDeleteRecords(
  organizationId: string,
  entityId: string,
  records: Array<{ id: string; recordVersion: number }>,
) {
  return sendJson<RecordBulkDeleteResult>(
    "POST",
    `/api/v1/organizations/${organizationId}/entities/${entityId}/records/bulk-delete`,
    { records },
  );
}

export type SavedFilter = {
  id: string;
  entityId: string;
  name: string;
  formatVersion: number;
  schemaVersionId: string;
  query: Record<string, unknown>;
  createdAt: string;
  updatedAt: string;
};

export function listSavedFilters(organizationId: string, entityId: string) {
  return getJson<{ items: SavedFilter[]; requestId: string }>(
    `/api/v1/organizations/${organizationId}/entities/${entityId}/saved-filters`,
  );
}

export function createSavedFilter(
  organizationId: string,
  entityId: string,
  payload: { name: string; query: Record<string, unknown> },
) {
  return sendJson<{ savedFilter: SavedFilter; requestId: string }>(
    "POST",
    `/api/v1/organizations/${organizationId}/entities/${entityId}/saved-filters`,
    payload,
  );
}

export function getSavedFilter(organizationId: string, filterId: string) {
  return getJson<{ savedFilter: SavedFilter; requestId: string }>(
    `/api/v1/organizations/${organizationId}/saved-filters/${filterId}`,
  );
}

export function deleteSavedFilter(organizationId: string, filterId: string) {
  return sendJson<{ savedFilter: SavedFilter; requestId: string }>(
    "DELETE",
    `/api/v1/organizations/${organizationId}/saved-filters/${filterId}`,
  );
}

export type RecordExportRequest = {
  mode: "selected" | "filtered" | "all";
  recordIds?: string[];
  query?: RecordQueryRequest;
};

export type ExportArtifact = {
  id: string;
  entityId: string;
  status: string;
  rowCount: number;
  expiresAt: string;
  createdAt: string;
  requestId: string;
};

export function createRecordExport(
  organizationId: string,
  entityId: string,
  payload: RecordExportRequest,
) {
  return sendJson<ExportArtifact>(
    "POST",
    `/api/v1/organizations/${organizationId}/entities/${entityId}/records/export`,
    payload,
  );
}

export async function downloadRecordExport(organizationId: string, exportId: string) {
  const response = await fetch(
    `/api/v1/organizations/${organizationId}/exports/${exportId}/download`,
    {
      credentials: "include",
      headers: { Accept: "*/*" },
    },
  );
  if (!response.ok) {
    throw await parseError(response);
  }
  return response.blob();
}

export function updateRecord(
  organizationId: string,
  recordId: string,
  payload: {
    schemaVersionId: string;
    expectedRecordVersion: number;
    changes: Record<string, unknown>;
    unsetFieldIds?: string[];
  },
) {
  return sendJson<{ record: EntityRecord; requestId: string }>(
    "PATCH",
    `/api/v1/organizations/${organizationId}/records/${recordId}`,
    {
      schemaVersionId: payload.schemaVersionId,
      expectedRecordVersion: payload.expectedRecordVersion,
      changes: payload.changes,
      unsetFieldIds: payload.unsetFieldIds,
    },
    { "If-Match": recordEtag(payload.expectedRecordVersion) },
  );
}
