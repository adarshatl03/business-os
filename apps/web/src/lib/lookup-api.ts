import { IdentityApiError, type ApiErrorBody } from "@/lib/identity-api";

export type LookupItem = {
  id: string;
  label: string | null;
  missing: boolean;
};

export type LookupSearchResult = {
  items: LookupItem[];
  pageSize: number;
  hasMore: boolean;
  nextCursor: string | null;
  requestId: string;
};

async function parseError(response: Response): Promise<IdentityApiError> {
  try {
    const body = (await response.json()) as ApiErrorBody;
    return new IdentityApiError(response.status, body);
  } catch {
    return new IdentityApiError(response.status, null);
  }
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

function lookupQuery(search: string, cursor?: string | null, pageSize = 20): string {
  const params = new URLSearchParams({ pageSize: String(pageSize) });
  if (search.trim()) {
    params.set("search", search.trim());
  }
  if (cursor) {
    params.set("cursor", cursor);
  }
  return params.toString();
}

export function searchRecordLookups(
  organizationId: string,
  entityId: string,
  search: string,
  cursor?: string | null,
) {
  return getJson<LookupSearchResult>(
    `/api/v1/organizations/${organizationId}/entities/${entityId}/lookups?${lookupQuery(search, cursor)}`,
  );
}

export function searchUserLookups(organizationId: string, search: string, cursor?: string | null) {
  return getJson<LookupSearchResult>(
    `/api/v1/organizations/${organizationId}/lookups/users?${lookupQuery(search, cursor)}`,
  );
}
