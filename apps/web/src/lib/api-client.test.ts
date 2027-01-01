import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { getHealth, getReady, registerAccount } from "./api-client";

const contract = JSON.parse(
  readFileSync(path.resolve(__dirname, "../../../../contracts/openapi.v1.json"), "utf8"),
) as {
  paths: Record<string, unknown>;
  components: { schemas: Record<string, { required?: string[] }> };
};

describe("typed API client contract", () => {
  it("covers the generated health, ready, identity and organization paths", () => {
    expect(Object.keys(contract.paths).sort()).toEqual([
      "/api/v1/auth/csrf",
      "/api/v1/auth/login",
      "/api/v1/auth/logout",
      "/api/v1/auth/logout-all",
      "/api/v1/auth/me",
      "/api/v1/auth/mfa/confirm",
      "/api/v1/auth/mfa/enroll",
      "/api/v1/auth/mfa/verify",
      "/api/v1/auth/password/forgot",
      "/api/v1/auth/password/reset",
      "/api/v1/auth/register",
      "/api/v1/auth/resend-verification",
      "/api/v1/auth/verify-email",
      "/api/v1/health",
      "/api/v1/invitations/{invitation_id}/accept",
      "/api/v1/operator/organizations/{organization_id}/mark-deleted",
      "/api/v1/operator/organizations/{organization_id}/support-grants",
      "/api/v1/operator/organizations/{organization_id}/support-view",
      "/api/v1/operator/organizations/{organization_id}/suspend",
      "/api/v1/operator/organizations/{organization_id}/unsuspend",
      "/api/v1/organizations",
      "/api/v1/organizations/current",
      "/api/v1/organizations/{organization_id}",
      "/api/v1/organizations/{organization_id}/applications",
      "/api/v1/organizations/{organization_id}/applications/{application_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/archive",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/dependencies",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/reorder",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/dependencies",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/options",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/options/reorder",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/options/{option_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/form-selection",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms/runtime",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms/{form_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms/{form_id}/runtime",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/views",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/history",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/history/{run_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/preview",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/recovery",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/{preview_id}/approve",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/{preview_id}/execute",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/navigation",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/navigation/reorder",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/navigation/{item_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/preview",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/publish",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/republish",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/rollback",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/runtime",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/schema-changes",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/unpublish",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/validate",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/versions",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/views/{view_id}",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/views/{view_id}/preview",
      "/api/v1/organizations/{organization_id}/applications/{application_id}/views/{view_id}/runtime",
      "/api/v1/organizations/{organization_id}/audit-events",
      "/api/v1/organizations/{organization_id}/close",
      "/api/v1/organizations/{organization_id}/deletion-requests",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/form-selection",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/forms/runtime",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/forms/{form_id}/runtime",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/imports",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/lookups",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/records",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/bulk-delete",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/deleted",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/export",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/query",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/saved-filters",
      "/api/v1/organizations/{organization_id}/entities/{entity_id}/schema",
      "/api/v1/organizations/{organization_id}/export",
      "/api/v1/organizations/{organization_id}/exports/{export_id}",
      "/api/v1/organizations/{organization_id}/exports/{export_id}/download",
      "/api/v1/organizations/{organization_id}/files/uploads",
      "/api/v1/organizations/{organization_id}/files/{file_id}",
      "/api/v1/organizations/{organization_id}/files/{file_id}/download",
      "/api/v1/organizations/{organization_id}/files/{file_id}/finalize",
      "/api/v1/organizations/{organization_id}/import-jobs/{job_id}",
      "/api/v1/organizations/{organization_id}/import-jobs/{job_id}/cancel",
      "/api/v1/organizations/{organization_id}/imports/{import_id}",
      "/api/v1/organizations/{organization_id}/imports/{import_id}/commit",
      "/api/v1/organizations/{organization_id}/imports/{import_id}/errors",
      "/api/v1/organizations/{organization_id}/invitations",
      "/api/v1/organizations/{organization_id}/invitations/{invitation_id}/revoke",
      "/api/v1/organizations/{organization_id}/lookups/users",
      "/api/v1/organizations/{organization_id}/members",
      "/api/v1/organizations/{organization_id}/members/{membership_id}",
      "/api/v1/organizations/{organization_id}/members/{membership_id}/roles",
      "/api/v1/organizations/{organization_id}/members/{membership_id}/roles/{role_key}",
      "/api/v1/organizations/{organization_id}/records/{record_id}",
      "/api/v1/organizations/{organization_id}/records/{record_id}/attachments",
      "/api/v1/organizations/{organization_id}/records/{record_id}/attachments/{attachment_id}",
      "/api/v1/organizations/{organization_id}/records/{record_id}/history",
      "/api/v1/organizations/{organization_id}/records/{record_id}/restore",
      "/api/v1/organizations/{organization_id}/reopen",
      "/api/v1/organizations/{organization_id}/roles",
      "/api/v1/organizations/{organization_id}/runtime/applications",
      "/api/v1/organizations/{organization_id}/saved-filters/{filter_id}",
      "/api/v1/organizations/{organization_id}/support-grants",
      "/api/v1/organizations/{organization_id}/support-grants/{grant_id}/approve",
      "/api/v1/organizations/{organization_id}/support-grants/{grant_id}/revoke",
      "/api/v1/organizations/{organization_id}/switch",
      "/api/v1/organizations/{organization_id}/transfer-owner",
      "/api/v1/ready",
    ]);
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

  it("posts a registration payload", async () => {
    const fetchImpl = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        status: "accepted",
        message: "If the address can be used, a verification email will be sent.",
        requestId: "web-02",
      }),
    });

    await expect(
      registerAccount(
        { email: "founder@example.com", password: "synthetic-pass-1" },
        {
          baseUrl: "http://127.0.0.1:8010",
          requestId: "web-02",
          fetchImpl: fetchImpl as unknown as typeof fetch,
        },
      ),
    ).resolves.toMatchObject({ status: "accepted", requestId: "web-02" });

    const [url, init] = fetchImpl.mock.calls[0] as [string, { method: string; body: string }];
    expect(url).toBe("http://127.0.0.1:8010/api/v1/auth/register");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({
      email: "founder@example.com",
      password: "synthetic-pass-1",
    });
  });
});
