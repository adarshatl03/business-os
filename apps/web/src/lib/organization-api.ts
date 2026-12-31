import { IdentityApiError, type ApiErrorBody } from "@/lib/identity-api";

export type Organization = {
  id: string;
  slug: string;
  name: string;
  timezone: string;
  status: string;
  policyRevision: number;
  lastMetadataExportedAt: string | null;
  pendingDeletionRequestId: string | null;
};

export type Member = {
  id: string;
  email: string;
  role: "owner" | "member";
  status: string;
};

export type Invitation = {
  id: string;
  email: string;
  role: "owner" | "member";
  status: string;
  expiresAt: string;
};

export type PolicyRole = {
  id: string;
  key: string;
  name: string;
  isSystem: boolean;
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

export function listInvitations(organizationId: string) {
  return getJson<{ invitations: Invitation[] }>(
    `/api/v1/organizations/${organizationId}/invitations`,
  );
}

export function inviteMember(organizationId: string, payload: { email: string; role?: string }) {
  return sendJson<{ invitation: { id: string; email: string } }>(
    "POST",
    `/api/v1/organizations/${organizationId}/invitations`,
    payload,
  );
}

export function revokeInvitation(organizationId: string, invitationId: string) {
  return sendJson<{ invitation: Invitation }>(
    "POST",
    `/api/v1/organizations/${organizationId}/invitations/${invitationId}/revoke`,
  );
}

export function listPolicyRoles(organizationId: string) {
  return getJson<{ roles: PolicyRole[] }>(`/api/v1/organizations/${organizationId}/roles`);
}

export function listMemberPolicyRoles(organizationId: string, membershipId: string) {
  return getJson<{ membershipId: string; roles: PolicyRole[] }>(
    `/api/v1/organizations/${organizationId}/members/${membershipId}/roles`,
  );
}

export function assignMemberPolicyRole(
  organizationId: string,
  membershipId: string,
  roleKey: string,
) {
  return sendJson<{ membershipId: string; roles: PolicyRole[] }>(
    "POST",
    `/api/v1/organizations/${organizationId}/members/${membershipId}/roles`,
    { roleKey },
  );
}

export function revokeMemberPolicyRole(
  organizationId: string,
  membershipId: string,
  roleKey: string,
) {
  return sendJson<{ membershipId: string; roles: PolicyRole[] }>(
    "DELETE",
    `/api/v1/organizations/${organizationId}/members/${membershipId}/roles/${roleKey}`,
  );
}

export function assignMemberRole(organizationId: string, membershipId: string, role: string) {
  return sendJson<{ member: Member }>(
    "PATCH",
    `/api/v1/organizations/${organizationId}/members/${membershipId}`,
    { role },
  );
}

export function revokeMember(organizationId: string, membershipId: string) {
  return sendJson<{ member: Member }>(
    "DELETE",
    `/api/v1/organizations/${organizationId}/members/${membershipId}`,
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

export function exportOrganization(
  organizationId: string,
  payload: { password: string; totpCode?: string },
) {
  return sendJson<{
    organization: Organization;
    workspaces: Array<{ id: string; name: string; isDefault: boolean }>;
    members: Member[];
    invitations: Array<{ id: string; email: string }>;
  }>("POST", `/api/v1/organizations/${organizationId}/export`, payload);
}

export function requestOrganizationDeletion(
  organizationId: string,
  payload: { password: string; totpCode?: string },
) {
  return sendJson<{
    deletionRequest: { id: string; status: string };
    organization: Organization;
  }>("POST", `/api/v1/organizations/${organizationId}/deletion-requests`, payload);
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
