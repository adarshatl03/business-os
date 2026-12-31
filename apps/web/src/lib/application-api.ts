import { IdentityApiError, type ApiErrorBody } from "@/lib/identity-api";

export type Application = {
  id: string;
  organizationId: string;
  workspaceId: string;
  name: string;
  slug: string;
  description: string;
  icon: string;
  status: string;
  draftRevision: number;
  activeVersionId: string | null;
};

export type Entity = {
  id: string;
  organizationId: string;
  applicationId: string;
  name: string;
  alias: string;
  status: string;
  draftRevision: number;
  activeVersionId: string | null;
};

export type FieldOption = {
  id: string;
  fieldId: string;
  label: string;
  sortOrder: number;
  status: string;
};

export type EntityField = {
  id: string;
  organizationId: string;
  entityId: string;
  alias: string;
  label: string;
  description: string;
  fieldType: string;
  required: boolean;
  unique: boolean;
  readOnly: boolean;
  searchable: boolean;
  indexed: boolean;
  defaultValue: unknown;
  validation: unknown;
  configuration: Record<string, unknown>;
  status: string;
  sortOrder: number;
  options: FieldOption[];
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
): Promise<T> {
  const csrfToken = await getCsrfToken();
  const response = await fetch(path, {
    method,
    credentials: "include",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      "X-CSRFToken": csrfToken,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  return (await response.json()) as T;
}

function applicationsPath(organizationId: string, suffix = "") {
  return `/api/v1/organizations/${organizationId}/applications${suffix}`;
}

export function listApplications(organizationId: string) {
  return getJson<{ applications: Application[] }>(applicationsPath(organizationId));
}

export function createApplication(
  organizationId: string,
  payload: { name: string; slug?: string },
) {
  return sendJson<{ application: Application }>("POST", applicationsPath(organizationId), payload);
}

export function getApplication(organizationId: string, applicationId: string) {
  return getJson<{ application: Application }>(
    applicationsPath(organizationId, `/${applicationId}`),
  );
}

export function listEntities(organizationId: string, applicationId: string) {
  return getJson<{
    applicationId: string;
    draftRevision: number;
    entities: Entity[];
  }>(applicationsPath(organizationId, `/${applicationId}/entities`));
}

export function createEntity(
  organizationId: string,
  applicationId: string,
  payload: { expectedDraftRevision: number; name: string; alias?: string },
) {
  return sendJson<{
    applicationId: string;
    draftRevision: number;
    entity: Entity;
  }>("POST", applicationsPath(organizationId, `/${applicationId}/entities`), payload);
}

export function getEntity(organizationId: string, applicationId: string, entityId: string) {
  return getJson<{
    applicationId: string;
    draftRevision: number;
    entity: Entity;
  }>(applicationsPath(organizationId, `/${applicationId}/entities/${entityId}`));
}

export function updateEntity(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: { expectedDraftRevision: number; name: string },
) {
  return sendJson<{
    applicationId: string;
    draftRevision: number;
    entity: Entity;
  }>("PATCH", applicationsPath(organizationId, `/${applicationId}/entities/${entityId}`), payload);
}

export function detachEntity(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{ applicationId: string; draftRevision: number }>(
    "DELETE",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}`),
    payload,
  );
}

export function listEntityFields(organizationId: string, applicationId: string, entityId: string) {
  return getJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    fields: EntityField[];
    archivedFields: EntityField[];
  }>(applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/fields`));
}

export function createEntityField(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: {
    expectedDraftRevision: number;
    label: string;
    fieldType: string;
    alias?: string;
    required?: boolean;
    configuration?: Record<string, unknown>;
  },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    field: EntityField;
  }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/fields`),
    payload,
  );
}

export function updateEntityField(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
  payload: {
    expectedDraftRevision: number;
    label?: string;
    description?: string;
    required?: boolean;
    unique?: boolean;
    readOnly?: boolean;
    searchable?: boolean;
    indexed?: boolean;
    configuration?: Record<string, unknown>;
    status?: "active" | "deprecated";
  },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    field: EntityField;
  }>(
    "PATCH",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/fields/${fieldId}`),
    payload,
  );
}

export function archiveEntityField(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    field: EntityField;
  }>(
    "DELETE",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/fields/${fieldId}`),
    payload,
  );
}

export function reorderEntityFields(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: { expectedDraftRevision: number; fieldIds: string[] },
) {
  return sendJson<{
    draftRevision: number;
    fields: EntityField[];
  }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/fields/reorder`),
    payload,
  );
}

export function createFieldOption(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
  payload: { expectedDraftRevision: number; label: string },
) {
  return sendJson<{
    draftRevision: number;
    option: FieldOption;
  }>(
    "POST",
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/fields/${fieldId}/options`,
    ),
    payload,
  );
}

export function updateFieldOption(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
  optionId: string,
  payload: { expectedDraftRevision: number; label: string },
) {
  return sendJson<{
    draftRevision: number;
    option: FieldOption;
  }>(
    "PATCH",
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/fields/${fieldId}/options/${optionId}`,
    ),
    payload,
  );
}

export function reorderFieldOptions(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
  payload: { expectedDraftRevision: number; optionIds: string[] },
) {
  return sendJson<{
    draftRevision: number;
    options: FieldOption[];
  }>(
    "POST",
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/fields/${fieldId}/options/reorder`,
    ),
    payload,
  );
}

export function archiveFieldOption(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
  optionId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{
    draftRevision: number;
    option: FieldOption;
  }>(
    "DELETE",
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/fields/${fieldId}/options/${optionId}`,
    ),
    payload,
  );
}
