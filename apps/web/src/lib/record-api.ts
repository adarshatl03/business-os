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
  method: "POST" | "PATCH",
  path: string,
  body: unknown,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  const csrfToken = await getCsrfToken();
  const response = await fetch(path, {
    method,
    credentials: "include",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      "X-CSRFToken": csrfToken,
      ...extraHeaders,
    },
    body: JSON.stringify(body),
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

export function getRecord(organizationId: string, recordId: string) {
  return getJson<{ record: EntityRecord; requestId: string }>(
    `/api/v1/organizations/${organizationId}/records/${recordId}`,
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
