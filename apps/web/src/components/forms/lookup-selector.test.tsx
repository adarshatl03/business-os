import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LookupSelector } from "./lookup-selector";

const organizationId = "11111111-1111-4111-8111-111111111111";
const entityId = "22222222-2222-4222-8222-222222222222";
const vendorId = "33333333-3333-4333-8333-333333333333";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("LookupSelector", () => {
  it("searches authorized lookup pages and keeps a stale value visible", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("cursor=page-2")) {
        return new Response(
          JSON.stringify({
            items: [{ id: vendorId, label: "Acme Ink", missing: false }],
            pageSize: 20,
            hasMore: false,
            nextCursor: null,
            requestId: "r2",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({
          items: [
            { id: "44444444-4444-4444-8444-444444444444", label: "Acme Paper", missing: false },
          ],
          pageSize: 20,
          hasMore: true,
          nextCursor: "page-2",
          requestId: "r1",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    const onChange = vi.fn();
    render(
      <LookupSelector
        fieldId="vendor"
        label="Vendor"
        fieldType="lookup"
        organizationId={organizationId}
        targetEntityId={entityId}
        lookupAccess="search"
        value={vendorId}
        lookupDisplay={{ id: vendorId, label: null, missing: true }}
        onChange={onChange}
      />,
    );

    expect(screen.getByText("Unavailable lookup")).toBeVisible();
    await waitFor(() => {
      expect(screen.getByRole("option", { name: "Acme Paper" })).toBeVisible();
    });
    await userEvent.click(screen.getByRole("button", { name: "Load more" }));
    await waitFor(() => {
      expect(screen.getByRole("option", { name: "Acme Ink" })).toBeVisible();
    });
    await userEvent.click(screen.getByRole("option", { name: "Acme Ink" }));
    expect(onChange).toHaveBeenCalledWith(vendorId);
    expect(fetchMock).toHaveBeenCalled();
  });

  it("does not query live lookups in isolated preview", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(
      <LookupSelector
        fieldId="approver"
        label="Approver"
        fieldType="user"
        lookupAccess="isolated"
        value=""
      />,
    );
    expect(screen.getByLabelText("Approver")).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Lookup search is unavailable in draft preview.",
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
