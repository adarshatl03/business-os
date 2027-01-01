import { describe, expect, it, vi } from "vitest";

import { createEntityRecord, updateRecord } from "./record-api";

const record = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  organizationId: "org-1",
  entityId: "entity-1",
  schemaVersionId: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1",
  recordVersion: 1,
  data: {},
  lookups: {},
  createdById: null,
  updatedById: null,
  createdAt: "2027-01-01T00:00:00Z",
  updatedAt: "2027-01-01T00:00:00Z",
};

describe("record API client", () => {
  it("sends Idempotency-Key on create and If-Match on update", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf") && (!init || init.method === undefined)) {
        return { ok: true, json: async () => ({ csrfToken: "csrf", requestId: "web" }) };
      }
      return { ok: true, json: async () => ({ record, requestId: "web" }) };
    });
    vi.stubGlobal("fetch", fetchImpl);

    await createEntityRecord("org-1", "entity-1", {
      schemaVersionId: record.schemaVersionId,
      data: { title: "Paper" },
      idempotencyKey: "create-key-1",
    });
    await updateRecord("org-1", record.id, {
      schemaVersionId: record.schemaVersionId,
      expectedRecordVersion: 2,
      changes: { title: "Stapler" },
    });

    const createCall = fetchImpl.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith("/entities/entity-1/records") && init?.method === "POST",
    );
    const updateCall = fetchImpl.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith(`/records/${record.id}`) && init?.method === "PATCH",
    );
    expect(createCall?.[1]?.headers).toMatchObject({ "Idempotency-Key": "create-key-1" });
    expect(updateCall?.[1]?.headers).toMatchObject({ "If-Match": '"record-2"' });
    expect(JSON.parse(String(updateCall?.[1]?.body))).toMatchObject({
      expectedRecordVersion: 2,
      changes: { title: "Stapler" },
    });
    vi.unstubAllGlobals();
  });
});
