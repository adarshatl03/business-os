export type HealthResponse = {
  status: "ok";
  service: string;
  requestId: string;
};

export type ReadyResponse = {
  status: "ready" | "unavailable";
  service: string;
  database: "ok" | "unavailable";
  requestId: string;
};

export type AcceptedResponse = {
  status: "accepted";
  message: string;
  requestId: string;
};

export type VerifiedResponse = {
  status: "verified";
  requestId: string;
};

export type CsrfResponse = {
  csrfToken: string;
  requestId: string;
};

export type SessionResponse = {
  status: "authenticated";
  user: { id: string; email: string; state: string };
  requestId: string;
};

export type ResetResponse = {
  status: "reset";
  message: string;
  requestId: string;
};

export type ApiClientOptions = {
  baseUrl: string;
  requestId?: string;
  fetchImpl?: typeof fetch;
};

async function getJson<T>(path: string, options: ApiClientOptions): Promise<T> {
  const fetchImpl = options.fetchImpl ?? fetch;
  const headers = new Headers({ Accept: "application/json" });
  if (options.requestId) {
    headers.set("X-Request-Id", options.requestId);
  }
  const response = await fetchImpl(`${options.baseUrl}${path}`, {
    headers,
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(`API ${path} failed with ${response.status}`);
  }
  return (await response.json()) as T;
}

export function getHealth(options: ApiClientOptions): Promise<HealthResponse> {
  return getJson<HealthResponse>("/api/v1/health", options);
}

export function getReady(options: ApiClientOptions): Promise<ReadyResponse> {
  return getJson<ReadyResponse>("/api/v1/ready", options);
}

async function postJson<T>(
  path: string,
  body: unknown,
  options: ApiClientOptions & { csrfToken?: string },
): Promise<T> {
  const fetchImpl = options.fetchImpl ?? fetch;
  const headers = new Headers({
    Accept: "application/json",
    "Content-Type": "application/json",
  });
  if (options.requestId) {
    headers.set("X-Request-Id", options.requestId);
  }
  if (options.csrfToken) {
    headers.set("X-CSRFToken", options.csrfToken);
  }
  const response = await fetchImpl(`${options.baseUrl}${path}`, {
    method: "POST",
    headers,
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(`API ${path} failed with ${response.status}`);
  }
  return (await response.json()) as T;
}

export function registerAccount(
  payload: { email: string; password: string },
  options: ApiClientOptions,
): Promise<AcceptedResponse> {
  return postJson<AcceptedResponse>("/api/v1/auth/register", payload, options);
}

export function verifyEmail(
  payload: { token: string },
  options: ApiClientOptions,
): Promise<VerifiedResponse> {
  return postJson<VerifiedResponse>("/api/v1/auth/verify-email", payload, options);
}

export function resendVerification(
  payload: { email: string },
  options: ApiClientOptions,
): Promise<AcceptedResponse> {
  return postJson<AcceptedResponse>("/api/v1/auth/resend-verification", payload, options);
}

export function getCsrf(options: ApiClientOptions): Promise<CsrfResponse> {
  return getJson<CsrfResponse>("/api/v1/auth/csrf", options);
}

export function loginAccount(
  payload: { email: string; password: string },
  options: ApiClientOptions & { csrfToken: string },
): Promise<SessionResponse> {
  return postJson<SessionResponse>("/api/v1/auth/login", payload, options);
}

export function getSession(options: ApiClientOptions): Promise<SessionResponse> {
  return getJson<SessionResponse>("/api/v1/auth/me", options);
}

export async function logoutAccount(
  options: ApiClientOptions & { csrfToken: string },
): Promise<void> {
  const fetchImpl = options.fetchImpl ?? fetch;
  const headers = new Headers({ Accept: "application/json" });
  if (options.requestId) {
    headers.set("X-Request-Id", options.requestId);
  }
  headers.set("X-CSRFToken", options.csrfToken);
  const response = await fetchImpl(`${options.baseUrl}/api/v1/auth/logout`, {
    method: "POST",
    headers,
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(`API /api/v1/auth/logout failed with ${response.status}`);
  }
}

export async function logoutAllSessions(
  options: ApiClientOptions & { csrfToken: string },
): Promise<void> {
  const fetchImpl = options.fetchImpl ?? fetch;
  const headers = new Headers({ Accept: "application/json" });
  if (options.requestId) {
    headers.set("X-Request-Id", options.requestId);
  }
  headers.set("X-CSRFToken", options.csrfToken);
  const response = await fetchImpl(`${options.baseUrl}/api/v1/auth/logout-all`, {
    method: "POST",
    headers,
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(`API /api/v1/auth/logout-all failed with ${response.status}`);
  }
}

export function requestPasswordReset(
  payload: { email: string },
  options: ApiClientOptions & { csrfToken: string },
): Promise<AcceptedResponse> {
  return postJson<AcceptedResponse>("/api/v1/auth/password/forgot", payload, options);
}

export function resetPassword(
  payload: { token: string; password: string },
  options: ApiClientOptions & { csrfToken: string },
): Promise<ResetResponse> {
  return postJson<ResetResponse>("/api/v1/auth/password/reset", payload, options);
}
