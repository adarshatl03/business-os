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
  const response = await fetchImpl(`${options.baseUrl}${path}`, { headers });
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
