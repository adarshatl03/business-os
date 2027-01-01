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

export type ApplicationVersion = {
  id: string;
  applicationId: string;
  sequence: number;
  sourceDraftRevision: number;
  checksum: string;
  publishedAt: string;
};

export type DraftValidationIssue = {
  path: string;
  code: string;
  message: string;
};

export type NavigationItem = {
  id: string;
  applicationId: string;
  label: string;
  sortOrder: number;
  targetEntityId: string | null;
  targetViewId: string | null;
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

export type RuntimeApplicationSummary = {
  id: string;
  slug: string;
  name: string;
  description: string;
  icon: string;
  applicationVersionId: string;
};

export type RuntimeNavigationItem = {
  label: string;
  order: number;
  entityId: string | null;
  viewId: string | null;
};

export type RuntimeApplication = {
  applicationId: string;
  applicationVersionId: string;
  slug: string;
  name: string;
  description: string;
  icon: string;
  navigation: RuntimeNavigationItem[];
};

export function listRuntimeApplications(organizationId: string) {
  return getJson<{ applications: RuntimeApplicationSummary[] }>(
    `/api/v1/organizations/${organizationId}/runtime/applications`,
  );
}

export function getRuntimeApplication(organizationId: string, applicationId: string) {
  return getJson<RuntimeApplication>(applicationsPath(organizationId, `/${applicationId}/runtime`));
}

export type RuntimeView = {
  applicationId: string;
  applicationVersionId: string;
  viewId: string;
  viewVersionId: string;
  entityId: string;
  name: string;
  kind: string;
  columns: Array<{ fieldId: string; label: string }>;
  sort: Array<{ fieldId: string; direction: "asc" | "desc" }>;
  filter: unknown;
  actions: string[];
  forms: { create: string | null; edit: string | null; view: string | null };
};

export function getRuntimeView(organizationId: string, applicationId: string, viewId: string) {
  return getJson<RuntimeView>(
    applicationsPath(organizationId, `/${applicationId}/views/${viewId}/runtime`),
  );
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

export function updateApplication(
  organizationId: string,
  applicationId: string,
  payload: {
    expectedDraftRevision: number;
    name?: string;
    description?: string;
    icon?: string;
  },
) {
  return sendJson<{ application: Application }>(
    "PATCH",
    applicationsPath(organizationId, `/${applicationId}`),
    payload,
  );
}

export function listApplicationVersions(organizationId: string, applicationId: string) {
  return getJson<{ applicationId: string; versions: ApplicationVersion[] }>(
    applicationsPath(organizationId, `/${applicationId}/versions`),
  );
}

export type ApplicationPreviewMode = "synthetic" | "live";

export type ApplicationPreviewField = {
  id: string;
  label: string;
  fieldType: string;
  sampleValue?: unknown;
};

export type ApplicationPreviewRecord = {
  id: string;
  recordVersion: number;
  data: Record<string, unknown>;
};

export type ApplicationPreviewEntity = {
  id: string;
  name: string;
  alias: string;
  fields: ApplicationPreviewField[];
  records: ApplicationPreviewRecord[];
};

export type ApplicationPreview = {
  formatVersion: number;
  applicationId: string;
  draftRevision: number;
  mode: ApplicationPreviewMode;
  mutatesLiveRecords: boolean;
  entities: ApplicationPreviewEntity[];
};

export function getApplicationPreview(
  organizationId: string,
  applicationId: string,
  mode: ApplicationPreviewMode = "synthetic",
) {
  return getJson<ApplicationPreview>(
    applicationsPath(organizationId, `/${applicationId}/preview?mode=${mode}`),
  );
}

export function validateApplication(organizationId: string, applicationId: string) {
  return sendJson<{
    applicationId: string;
    draftRevision: number;
    valid: boolean;
    issues: DraftValidationIssue[];
  }>("POST", applicationsPath(organizationId, `/${applicationId}/validate`));
}

export function publishApplication(
  organizationId: string,
  applicationId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{ application: Application; version: ApplicationVersion }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/publish`),
    payload,
  );
}

export function unpublishApplication(
  organizationId: string,
  applicationId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{ application: Application }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/unpublish`),
    payload,
  );
}

export function republishApplication(
  organizationId: string,
  applicationId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{ application: Application; version: ApplicationVersion }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/republish`),
    payload,
  );
}

export function rollbackApplication(
  organizationId: string,
  applicationId: string,
  payload: { expectedDraftRevision: number; versionId: string },
) {
  return sendJson<{ application: Application; version: ApplicationVersion }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/rollback`),
    payload,
  );
}

export function archiveApplication(
  organizationId: string,
  applicationId: string,
  payload: { expectedDraftRevision: number },
) {
  return sendJson<{ application: Application }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/archive`),
    payload,
  );
}

export function listNavigation(organizationId: string, applicationId: string) {
  return getJson<{
    applicationId: string;
    draftRevision: number;
    items: NavigationItem[];
  }>(applicationsPath(organizationId, `/${applicationId}/navigation`));
}

export function createNavigationItem(
  organizationId: string,
  applicationId: string,
  payload: {
    expectedDraftRevision: number;
    label: string;
    targetEntityId?: string | null;
  },
) {
  return sendJson<{
    applicationId: string;
    draftRevision: number;
    item: NavigationItem;
  }>("POST", applicationsPath(organizationId, `/${applicationId}/navigation`), payload);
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
    validation?: unknown;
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

export type FieldDependencies = {
  applicationId: string;
  entityId: string;
  fieldId: string;
  referenced: boolean;
  canArchive: boolean;
  rules: { fieldId: string; entityId: string; alias: string }[];
  permissions: { id: string; roleKey: string; access: string }[];
  lookupLinks: { id: string }[];
  savedFilters: { id: string }[];
  forms: Record<string, unknown>[];
  views: Record<string, unknown>[];
  workflows: Record<string, unknown>[];
  templates: Record<string, unknown>[];
};

export function getFieldDependencies(
  organizationId: string,
  applicationId: string,
  entityId: string,
  fieldId: string,
) {
  return getJson<FieldDependencies>(
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/fields/${fieldId}/dependencies`,
    ),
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

export type EntityForm = {
  id: string;
  organizationId: string;
  applicationId: string;
  entityId: string;
  name: string;
  alias: string;
  status: string;
  draftRevision: number;
  draftDefinition: Record<string, unknown>;
  activeVersionId: string | null;
};

export function listEntityForms(organizationId: string, applicationId: string, entityId: string) {
  return getJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    forms: EntityForm[];
  }>(applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/forms`));
}

export function createEntityForm(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: { expectedDraftRevision: number; name: string; alias?: string },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    form: EntityForm;
  }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/forms`),
    payload,
  );
}

export type FormRuntimeField = {
  id: string;
  label: string;
  fieldType: string;
  required: boolean;
  readOnly: boolean;
  access: "read" | "write";
  options: { id: string; label: string }[];
  validation?: unknown;
  configuration?: Record<string, unknown>;
};

export type FormRuntime = {
  formId: string;
  entityId: string;
  applicationId: string;
  formVersionId: string | null;
  schemaVersionId: string | null;
  source: "draft" | "published";
  mode: "create" | "edit" | "view";
  modes: Array<"create" | "edit" | "view">;
  name: string;
  layout: unknown[];
  fields: FormRuntimeField[];
  values: Record<string, unknown>;
  lookups?: Record<string, { id: string; label: string | null; missing: boolean }>;
  recordId: string | null;
  recordVersion: number | null;
  requestId: string;
};

export function getDraftFormRuntime(
  organizationId: string,
  applicationId: string,
  entityId: string,
  formId: string,
  mode: "create" | "edit" | "view",
) {
  return getJson<FormRuntime>(
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/forms/${formId}/runtime?mode=${mode}`,
    ),
  );
}

export function getPublishedFormRuntime(
  organizationId: string,
  entityId: string,
  formId: string,
  mode: "create" | "edit" | "view",
  recordId?: string,
) {
  const params = new URLSearchParams({ mode });
  if (recordId) {
    params.set("recordId", recordId);
  }
  return getJson<FormRuntime>(
    `/api/v1/organizations/${organizationId}/entities/${entityId}/forms/${formId}/runtime?${params}`,
  );
}

export function getPublishedSelectedFormRuntime(
  organizationId: string,
  entityId: string,
  mode: "create" | "edit" | "view",
  options?: { recordId?: string; viewId?: string },
) {
  const params = new URLSearchParams({ mode });
  if (options?.recordId) {
    params.set("recordId", options.recordId);
  }
  if (options?.viewId) {
    params.set("viewId", options.viewId);
  }
  return getJson<FormRuntime>(
    `/api/v1/organizations/${organizationId}/entities/${entityId}/forms/runtime?${params}`,
  );
}

export type FormSelection = {
  formatVersion: 1;
  actions: {
    create: string | null;
    edit: string | null;
    view: string | null;
  };
  views: Array<{ viewId: string; formId: string }>;
};

export function getEntityFormSelection(
  organizationId: string,
  applicationId: string,
  entityId: string,
) {
  return getJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    selection: FormSelection;
  }>(applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/form-selection`));
}

export function updateEntityFormSelection(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: { expectedDraftRevision: number; selection: FormSelection },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    selection: FormSelection;
  }>(
    "PATCH",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/form-selection`),
    payload,
  );
}

export function getDraftSelectedFormRuntime(
  organizationId: string,
  applicationId: string,
  entityId: string,
  mode: "create" | "edit" | "view",
) {
  return getJson<FormRuntime>(
    applicationsPath(
      organizationId,
      `/${applicationId}/entities/${entityId}/forms/runtime?mode=${mode}`,
    ),
  );
}

export function updateEntityFormDraft(
  organizationId: string,
  applicationId: string,
  entityId: string,
  formId: string,
  payload: { expectedDraftRevision: number; definition: Record<string, unknown> },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    form: EntityForm;
  }>(
    "PATCH",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/forms/${formId}`),
    payload,
  );
}

export type EntityView = {
  id: string;
  organizationId: string;
  applicationId: string;
  entityId: string;
  name: string;
  alias: string;
  status: string;
  draftRevision: number;
  draftDefinition: Record<string, unknown>;
  activeVersionId: string | null;
};

export type ViewFormRef = {
  id: string;
  name: string;
  alias: string;
};

export function listEntityViews(organizationId: string, applicationId: string, entityId: string) {
  return getJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    views: EntityView[];
    forms: ViewFormRef[];
  }>(applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/views`));
}

export function createEntityView(
  organizationId: string,
  applicationId: string,
  entityId: string,
  payload: { expectedDraftRevision: number; name: string; alias?: string },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    view: EntityView;
  }>(
    "POST",
    applicationsPath(organizationId, `/${applicationId}/entities/${entityId}/views`),
    payload,
  );
}

export function getEntityView(organizationId: string, applicationId: string, viewId: string) {
  return getJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    view: EntityView;
  }>(applicationsPath(organizationId, `/${applicationId}/views/${viewId}`));
}

export function updateEntityViewDraft(
  organizationId: string,
  applicationId: string,
  viewId: string,
  payload: { expectedDraftRevision: number; definition: Record<string, unknown> },
) {
  return sendJson<{
    applicationId: string;
    entityId: string;
    draftRevision: number;
    entityDraftRevision: number;
    view: EntityView;
  }>("PATCH", applicationsPath(organizationId, `/${applicationId}/views/${viewId}`), payload);
}

export type ViewPreview = {
  applicationId: string;
  applicationDraftRevision: number;
  viewId: string;
  viewDraftRevision: number;
  entityId: string;
  source: "draft";
  liveRecords: boolean;
  definition: Record<string, unknown>;
  fields: Array<{
    id: string;
    label: string;
    fieldType: string;
    configuration: Record<string, unknown>;
    options: Array<{ id: string; label: string }>;
  }>;
  rows: Array<{ id: string; data: Record<string, unknown> }>;
  lookups: Record<string, never>;
  requestId: string;
};

export function getDraftViewPreview(organizationId: string, applicationId: string, viewId: string) {
  return getJson<ViewPreview>(
    applicationsPath(organizationId, `/${applicationId}/views/${viewId}/preview`),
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
