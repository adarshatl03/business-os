import { IdentityApiError, type ApiErrorBody } from "@/lib/identity-api";

export type Organization = {
  id: string;
  slug: string;
  name: string;
  timezone: string;
  status: string;
  policyRevision: number;
};

export type Member = {
  id: string;
  email: string;
  role: "owner" | "member";
  status: string;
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

async function sendJson<T>(method: "POST" | "PATCH", path: string, body?: unknown): Promise<T> {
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

export function listOrganizations() {
  return getJson<{ organizations: Organization[] }>("/api/v1/organizations");
}

export function createOrganization(payload: { name: string; slug: string; timezone?: string }) {
  return sendJson<{ organization: Organization }>("POST", "/api/v1/organizations", payload);
}

export function getOrganization(organizationId: string) {
  return getJson<{ organization: Organization }>(`/api/v1/organizations/${organizationId}`);
}

export function updateOrganization(
  organizationId: string,
  payload: { name?: string; timezone?: string },
) {
  return sendJson<{ organization: Organization }>(
    "PATCH",
    `/api/v1/organizations/${organizationId}`,
    payload,
  );
}

export function switchOrganization(organizationId: string) {
  return sendJson<{ organization: Organization }>(
    "POST",
    `/api/v1/organizations/${organizationId}/switch`,
  );
}

export function getCurrentOrganization() {
  return getJson<{ organization: Organization }>("/api/v1/organizations/current");
}

export function listMembers(organizationId: string) {
  return getJson<{ members: Member[] }>(`/api/v1/organizations/${organizationId}/members`);
}

export function inviteMember(organizationId: string, payload: { email: string; role?: string }) {
  return sendJson<{ invitation: { id: string; email: string } }>(
    "POST",
    `/api/v1/organizations/${organizationId}/invitations`,
    payload,
  );
}

export function assignMemberRole(organizationId: string, membershipId: string, role: string) {
  return sendJson<{ member: Member }>(
    "PATCH",
    `/api/v1/organizations/${organizationId}/members/${membershipId}`,
    { role },
  );
}

export function acceptInvitation(invitationId: string, token: string) {
  return sendJson<{ membership: { organizationId: string } }>(
    "POST",
    `/api/v1/invitations/${invitationId}/accept`,
    { token },
  );
}

export function closeOrganization(
  organizationId: string,
  payload: { password: string; totpCode?: string },
) {
  return sendJson<{ organization: Organization }>(
    "POST",
    `/api/v1/organizations/${organizationId}/close`,
    payload,
  );
}

export function reopenOrganization(
  organizationId: string,
  payload: { password: string; totpCode?: string },
) {
  return sendJson<{ organization: Organization }>(
    "POST",
    `/api/v1/organizations/${organizationId}/reopen`,
    payload,
  );
}

export function transferOwner(
  organizationId: string,
  payload: { membershipId: string; password: string; totpCode?: string },
) {
  return sendJson<{ previousOwner: Member; owner: Member }>(
    "POST",
    `/api/v1/organizations/${organizationId}/transfer-owner`,
    payload,
  );
}
