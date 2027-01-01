import { describe, expect, it, vi } from "vitest";

import { IdentityApiError } from "./identity-api";
import {
  isRetryableRecordSubmitError,
  nextCreateAttempt,
  submitRecordCreate,
} from "./record-submit";

const record = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  organizationId: "org-1",
  entityId: "entity-1",
  schemaVersionId: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1",
  recordVersion: 1,
  data: { title: "Paper" },
  lookups: {},
  createdById: null,
  updatedById: null,
  createdAt: "2027-01-01T00:00:00Z",
  updatedAt: "2027-01-01T00:00:00Z",
};

describe("record submit retries", () => {
  it("reuses the same create key for an identical payload", () => {
    const first = nextCreateAttempt(null, { title: "Paper" });
    const retry = nextCreateAttempt(first, { title: "Paper" });
    const changed = nextCreateAttempt(first, { title: "Stapler" });
    expect(retry.key).toBe(first.key);
    expect(changed.key).not.toBe(first.key);
  });

  it("retries an identical create with the same Idempotency-Key", async () => {
    const keys: string[] = [];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      const headers = init?.headers as Record<string, string>;
      keys.push(headers["Idempotency-Key"]);
      if (keys.length === 1) {
        return { ok: false, status: 503, json: async () => null };
      }
      return { ok: true, json: async () => ({ record, requestId: "web" }) };
    });
    vi.stubGlobal("fetch", fetchImpl);

    const attempt = nextCreateAttempt(null, { title: "Paper" });
    await expect(
      submitRecordCreate({
        organizationId: "org-1",
        entityId: "entity-1",
        schemaVersionId: record.schemaVersionId,
        data: { title: "Paper" },
        attempt,
      }),
    ).rejects.toBeInstanceOf(IdentityApiError);
    const created = await submitRecordCreate({
      organizationId: "org-1",
      entityId: "entity-1",
      schemaVersionId: record.schemaVersionId,
      data: { title: "Paper" },
      attempt: nextCreateAttempt(attempt, { title: "Paper" }),
    });
    expect(created.id).toBe(record.id);
    expect(keys).toEqual([attempt.key, attempt.key]);
    vi.unstubAllGlobals();
  });

  it("treats network and 5xx failures as retryable", () => {
    expect(isRetryableRecordSubmitError(new TypeError("Failed to fetch"))).toBe(true);
    expect(
      isRetryableRecordSubmitError(
        new IdentityApiError(503, {
          error: { code: "REQUEST_FAILED", message: "Unavailable.", requestId: "web" },
        }),
      ),
    ).toBe(true);
    expect(
      isRetryableRecordSubmitError(
        new IdentityApiError(409, {
          error: {
            code: "RECORD_VERSION_CONFLICT",
            message: "Stale.",
            requestId: "web",
          },
        }),
      ),
    ).toBe(false);
  });
});
