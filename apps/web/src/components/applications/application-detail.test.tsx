import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApplicationDetail } from "./application-detail";

const application = {
  id: "app-1",
  organizationId: "org-1",
  workspaceId: "ws-1",
  name: "Requests",
  slug: "requests",
  description: "",
  icon: "",
  status: "draft",
  draftRevision: 3,
  activeVersionId: null,
};

const entity = {
  id: "entity-1",
  organizationId: "org-1",
  applicationId: "app-1",
  name: "Purchase request",
  alias: "purchase-request",
  status: "active",
  draftRevision: 1,
  activeVersionId: null,
};

function jsonResponse(body: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => body };
}

describe("ApplicationDetail studio", () => {
  it("shows draft preview, validation issues, publish and version history", async () => {
    let status = "draft";
    let versions: Array<Record<string, unknown>> = [];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/switch") && init?.method === "POST") {
        return jsonResponse({ organization: {}, membership: {}, requestId: "web" });
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return jsonResponse({ csrfToken: "csrf", requestId: "web" });
      }
      if (url.endsWith("/applications/app-1") && (!init || init.method === undefined)) {
        return jsonResponse({ application: { ...application, status }, requestId: "web" });
      }
      if (url.endsWith("/applications/app-1/entities") && (!init || init.method === undefined)) {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 3,
          entities: [entity],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/versions")) {
        return jsonResponse({ applicationId: "app-1", versions, requestId: "web" });
      }
      if (url.includes("/applications/app-1/preview") && url.includes("mode=live")) {
        return jsonResponse({
          formatVersion: 1,
          applicationId: "app-1",
          draftRevision: 3,
          mode: "live",
          mutatesLiveRecords: false,
          entities: [
            {
              id: "entity-1",
              name: "Purchase request",
              alias: "purchase-request",
              fields: [{ id: "field-1", label: "Title", fieldType: "text" }],
              records: [
                {
                  id: "record-1",
                  recordVersion: 1,
                  data: { "field-1": "Live customer title" },
                },
              ],
            },
          ],
          requestId: "web",
        });
      }
      if (url.includes("/applications/app-1/preview")) {
        return jsonResponse({
          formatVersion: 1,
          applicationId: "app-1",
          draftRevision: 3,
          mode: "synthetic",
          mutatesLiveRecords: false,
          entities: [
            {
              id: "entity-1",
              name: "Purchase request",
              alias: "purchase-request",
              fields: [
                {
                  id: "field-1",
                  label: "Title",
                  fieldType: "text",
                  sampleValue: "Sample text",
                },
              ],
              records: [],
            },
          ],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/navigation") && (!init || init.method === undefined)) {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 3,
          items: [],
          requestId: "web",
        });
      }
      if (url.endsWith("/entities/entity-1/fields")) {
        return jsonResponse({
          applicationId: "app-1",
          entityId: "entity-1",
          draftRevision: 3,
          entityDraftRevision: 1,
          fields: [
            {
              id: "field-1",
              organizationId: "org-1",
              entityId: "entity-1",
              alias: "title",
              label: "Title",
              description: "",
              fieldType: "text",
              required: false,
              unique: false,
              readOnly: false,
              searchable: false,
              indexed: false,
              defaultValue: null,
              validation: [],
              configuration: {},
              status: "active",
              sortOrder: 0,
              options: [],
            },
          ],
          archivedFields: [],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/validate") && init?.method === "POST") {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 3,
          valid: false,
          issues: [
            {
              path: "entities.purchase-request",
              code: "INVALID_FIELD",
              message: "Dropdown fields need at least one option.",
            },
          ],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/publish") && init?.method === "POST") {
        status = "published";
        versions = [
          {
            id: "version-1",
            applicationId: "app-1",
            sequence: 1,
            sourceDraftRevision: 3,
            checksum: "sha256:abc",
            publishedAt: "2026-12-31T00:00:00Z",
          },
        ];
        return jsonResponse({
          application: { ...application, status, activeVersionId: "version-1" },
          version: versions[0],
          requestId: "web",
        });
      }
      return jsonResponse(null, false, 500);
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<ApplicationDetail organizationId="org-1" applicationId="app-1" />);
    expect(await screen.findByRole("heading", { name: "Draft preview" })).toBeVisible();
    expect(
      screen.getByText(
        "This preview uses synthetic sample values. It does not load or change live records.",
      ),
    ).toBeVisible();
    expect(await screen.findByRole("button", { name: "Check synthetic values" })).toBeVisible();
    expect(screen.getAllByLabelText("Title")).toHaveLength(2);
    expect(screen.getAllByLabelText("Title")[0]).toHaveValue("Sample text");
    expect(screen.getByRole("heading", { name: "Synthetic form check" })).toBeVisible();
    expect(screen.getByText("No published versions yet.")).toBeVisible();
    expect(fetchImpl.mock.calls.some(([input]) => String(input).includes("/records"))).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: "Preview live records" }));
    expect(await screen.findByDisplayValue("Live customer title")).toBeVisible();
    expect(
      screen.getByText("Live preview is read-only. It does not create or change records."),
    ).toBeVisible();
    expect(
      fetchImpl.mock.calls.some(
        ([input, init]) =>
          String(input).includes("/records") && init?.method && init.method !== "GET",
      ),
    ).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: "Validate draft" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Draft has validation issues.");
    expect(screen.getByText(/Dropdown fields need at least one option/)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Publish" }));
    expect(await screen.findByText("Application published.")).toBeVisible();
    expect(screen.getByText(/Version 1 · draft revision 3 · active/)).toBeVisible();
  });

  it("keeps synthetic preview when live preview is denied", async () => {
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/switch") && init?.method === "POST") {
        return jsonResponse({ organization: {}, membership: {}, requestId: "web" });
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return jsonResponse({ csrfToken: "csrf", requestId: "web" });
      }
      if (url.endsWith("/applications/app-1") && (!init || init.method === undefined)) {
        return jsonResponse({ application, requestId: "web" });
      }
      if (url.endsWith("/applications/app-1/entities") && (!init || init.method === undefined)) {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 3,
          entities: [entity],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/versions")) {
        return jsonResponse({ applicationId: "app-1", versions: [], requestId: "web" });
      }
      if (url.includes("/applications/app-1/preview") && url.includes("mode=live")) {
        return jsonResponse(
          {
            error: {
              code: "FORBIDDEN",
              message: "You cannot manage this organization.",
              requestId: "web",
            },
          },
          false,
          403,
        );
      }
      if (url.includes("/applications/app-1/preview")) {
        return jsonResponse({
          formatVersion: 1,
          applicationId: "app-1",
          draftRevision: 3,
          mode: "synthetic",
          mutatesLiveRecords: false,
          entities: [
            {
              id: "entity-1",
              name: "Purchase request",
              alias: "purchase-request",
              fields: [
                {
                  id: "field-1",
                  label: "Title",
                  fieldType: "text",
                  sampleValue: "Sample text",
                },
              ],
              records: [],
            },
          ],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/navigation") && (!init || init.method === undefined)) {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 3,
          items: [],
          requestId: "web",
        });
      }
      if (url.endsWith("/entities/entity-1/fields")) {
        return jsonResponse({
          applicationId: "app-1",
          entityId: "entity-1",
          draftRevision: 3,
          entityDraftRevision: 1,
          fields: [
            {
              id: "field-1",
              organizationId: "org-1",
              entityId: "entity-1",
              alias: "title",
              label: "Title",
              description: "",
              fieldType: "text",
              required: false,
              unique: false,
              readOnly: false,
              searchable: false,
              indexed: false,
              defaultValue: null,
              validation: [],
              configuration: {},
              status: "active",
              sortOrder: 0,
              options: [],
            },
          ],
          archivedFields: [],
          requestId: "web",
        });
      }
      return jsonResponse(null, false, 500);
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<ApplicationDetail organizationId="org-1" applicationId="app-1" />);
    expect(await screen.findByRole("button", { name: "Check synthetic values" })).toBeVisible();
    expect(screen.getAllByLabelText("Title")).toHaveLength(2);
    expect(screen.getAllByLabelText("Title")[0]).toHaveValue("Sample text");
    await userEvent.click(screen.getByRole("button", { name: "Preview live records" }));
    expect(await screen.findByText("Live preview requires record read access.")).toBeVisible();
    expect(screen.getAllByLabelText("Title")[0]).toHaveValue("Sample text");
    expect(
      screen.getByText(
        "This preview uses synthetic sample values. It does not load or change live records.",
      ),
    ).toBeVisible();
  });

  it("rolls back a compatible older version without rewriting history", async () => {
    let activeVersionId = "version-2";
    let versions = [
      {
        id: "version-2",
        applicationId: "app-1",
        sequence: 2,
        sourceDraftRevision: 5,
        checksum: "sha256:def",
        publishedAt: "2026-12-31T01:00:00Z",
      },
      {
        id: "version-1",
        applicationId: "app-1",
        sequence: 1,
        sourceDraftRevision: 3,
        checksum: "sha256:abc",
        publishedAt: "2026-12-31T00:00:00Z",
      },
    ];
    const fetchImpl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/switch") && init?.method === "POST") {
        return jsonResponse({ organization: {}, membership: {}, requestId: "web" });
      }
      if (url.endsWith("/api/v1/auth/csrf")) {
        return jsonResponse({ csrfToken: "csrf", requestId: "web" });
      }
      if (url.endsWith("/applications/app-1") && (!init || init.method === undefined)) {
        return jsonResponse({
          application: {
            ...application,
            status: "published",
            draftRevision: 5,
            activeVersionId,
          },
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/entities") && (!init || init.method === undefined)) {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 5,
          entities: [entity],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/versions")) {
        return jsonResponse({ applicationId: "app-1", versions, requestId: "web" });
      }
      if (url.includes("/applications/app-1/preview")) {
        return jsonResponse({
          formatVersion: 1,
          applicationId: "app-1",
          draftRevision: 5,
          mode: "synthetic",
          mutatesLiveRecords: false,
          entities: [],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/navigation") && (!init || init.method === undefined)) {
        return jsonResponse({
          applicationId: "app-1",
          draftRevision: 5,
          items: [],
          requestId: "web",
        });
      }
      if (url.endsWith("/entities/entity-1/fields")) {
        return jsonResponse({
          applicationId: "app-1",
          entityId: "entity-1",
          draftRevision: 5,
          entityDraftRevision: 1,
          fields: [],
          archivedFields: [],
          requestId: "web",
        });
      }
      if (url.endsWith("/applications/app-1/rollback") && init?.method === "POST") {
        activeVersionId = "version-1";
        versions = versions.map((version) => ({ ...version }));
        return jsonResponse({
          application: {
            ...application,
            status: "published",
            draftRevision: 5,
            activeVersionId,
          },
          version: versions[1],
          requestId: "web",
        });
      }
      return jsonResponse(null, false, 500);
    });
    vi.stubGlobal("fetch", fetchImpl);

    render(<ApplicationDetail organizationId="org-1" applicationId="app-1" />);
    expect(await screen.findByText(/Version 2 · draft revision 5 · active/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Roll back to version 2" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Roll back to version 1" }));
    expect(await screen.findByText("Rolled back to version 1.")).toBeVisible();
    expect(screen.getByText(/Version 1 · draft revision 3 · active/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Roll back to version 2" })).toBeVisible();
    expect(
      fetchImpl.mock.calls.some(
        ([input, init]) => String(input).includes("/rollback") && init?.method === "POST",
      ),
    ).toBe(true);
  });
});
