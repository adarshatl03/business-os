export type ApiFieldError = {
  field?: string;
  fieldId?: string;
  code?: string;
  message: string;
};

export type ApiIssue = {
  path: string;
  code: string;
  message: string;
};

export type ApiErrorBody = {
  error: {
    code: string;
    message: string;
    requestId: string;
    fields?: ApiFieldError[];
    issues?: ApiIssue[];
  };
};

export class IdentityApiError extends Error {
  status: number;
  code: string;
  fields: ApiFieldError[];
  issues: ApiIssue[];

  constructor(status: number, body: ApiErrorBody | null) {
    super(body?.error.message ?? `Request failed with ${status}`);
    this.status = status;
    this.code = body?.error.code ?? "REQUEST_FAILED";
    this.fields = body?.error.fields ?? [];
    this.issues = body?.error.issues ?? [];
  }
}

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

async function postJson<T>(path: string, body?: unknown): Promise<T> {
  const csrfToken = await getCsrfToken();
  const response = await fetch(path, {
    method: "POST",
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
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export type SessionUser = {
  id: string;
  email: string;
  state: string;
  mfaEnabled: boolean;
  privileged: boolean;
  mfaEnrollmentRequired: boolean;
};

export type SessionResponse = {
  status: "authenticated";
  user: SessionUser;
  requestId: string;
};

export type MfaRequiredResponse = {
  status: "mfa_required";
  challenge: string;
  requestId: string;
};

export type LoginResult = SessionResponse | MfaRequiredResponse;

export async function getSession(): Promise<SessionResponse> {
  const response = await fetch("/api/v1/auth/me", {
    credentials: "include",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  return (await response.json()) as SessionResponse;
}

export function registerAccount(payload: { email: string; password: string }) {
  return postJson<{ status: "accepted"; message: string }>("/api/v1/auth/register", payload);
}

export function verifyEmail(payload: { token: string }) {
  return postJson<{ status: "verified" }>("/api/v1/auth/verify-email", payload);
}

export function resendVerification(payload: { email: string }) {
  return postJson<{ status: "accepted"; message: string }>(
    "/api/v1/auth/resend-verification",
    payload,
  );
}

export function loginAccount(payload: { email: string; password: string }) {
  return postJson<LoginResult>("/api/v1/auth/login", payload);
}

export function verifyMfa(payload: { challenge: string; code: string }) {
  return postJson<SessionResponse>("/api/v1/auth/mfa/verify", payload);
}

export function enrollMfa() {
  return postJson<{ secret: string; otpauthUrl: string; requestId: string }>(
    "/api/v1/auth/mfa/enroll",
  );
}

export function confirmMfa(payload: { code: string }) {
  return postJson<{ status: "mfa_enabled"; recoveryCodes: string[]; requestId: string }>(
    "/api/v1/auth/mfa/confirm",
    payload,
  );
}

export function logoutAccount() {
  return postJson<void>("/api/v1/auth/logout");
}

export function logoutAllSessions() {
  return postJson<void>("/api/v1/auth/logout-all");
}

export function requestPasswordReset(payload: { email: string }) {
  return postJson<{ status: "accepted"; message: string }>("/api/v1/auth/password/forgot", payload);
}

export function resetPassword(payload: { token: string; password: string }) {
  return postJson<{ status: "reset"; message: string }>("/api/v1/auth/password/reset", payload);
}
