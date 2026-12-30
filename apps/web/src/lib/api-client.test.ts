import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { getHealth, getReady } from "./api-client";

const contract = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/openapi.v1.json"), "utf8"),
) as {
  paths: Record<string, unknown>;
  components: { schemas: Record<string, { required?: string[] }> };
};

describe("typed API client contract", () => {
  it("covers the generated health and ready paths", () => {
    expect(Object.keys(contract.paths).sort()).toEqual(["/api/v1/health", "/api/v1/ready"]);
    expect(contract.components.schemas.Health.required).toEqual(["requestId", "service", "status"]);
    expect(contract.components.schemas.Ready.required).toEqual([
      "database",
      "requestId",
      "service",
      "status",
    ]);
  });

  it("requests health with a request id", async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok", service: "businessos-api", requestId: "web-01" }),
    });

    await expect(
      getHealth({
        baseUrl: "http://127.0.0.1:8010",
        requestId: "web-01",
        fetchImpl: fetchImpl as unknown as typeof fetch,
      }),
    ).resolves.toEqual({ status: "ok", service: "businessos-api", requestId: "web-01" });

    expect(fetchImpl).toHaveBeenCalledOnce();
    const [, init] = fetchImpl.mock.calls[0] as [string, { headers: Headers }];
    expect(init.headers.get("X-Request-Id")).toBe("web-01");
  });

  it("surfaces a failed readiness response", async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: false,
      status: 503,
      json: async () => ({}),
    });

    await expect(
      getReady({
        baseUrl: "http://127.0.0.1:8010",
        fetchImpl: fetchImpl as unknown as typeof fetch,
      }),
    ).rejects.toThrow("API /api/v1/ready failed with 503");
  });
});
