import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { FormLayout } from "./form-layout";

describe("FormLayout", () => {
  it("renders sections, groups, columns and stacked field controls", () => {
    render(
      <FormLayout
        nodes={[
          {
            id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
            kind: "section",
            label: "Request",
            children: [
              {
                id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2",
                kind: "columns",
                count: 2,
                children: [
                  {
                    id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
                    kind: "field",
                    fieldId: "33333333-3333-4333-8333-333333333333",
                    span: 6,
                  },
                  {
                    id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4",
                    kind: "group",
                    label: "Totals",
                    children: [
                      {
                        id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa5",
                        kind: "field",
                        fieldId: "44444444-4444-4444-8444-444444444444",
                        span: 12,
                      },
                    ],
                  },
                ],
              },
            ],
          },
        ]}
        fieldsById={{
          "33333333-3333-4333-8333-333333333333": {
            id: "33333333-3333-4333-8333-333333333333",
            label: "Title",
            fieldType: "text",
          },
          "44444444-4444-4444-8444-444444444444": {
            id: "44444444-4444-4444-8444-444444444444",
            label: "Amount",
            fieldType: "currency",
          },
        }}
      />,
    );
    expect(screen.getByRole("heading", { name: "Request" })).toBeVisible();
    expect(screen.getByRole("heading", { name: "Totals" })).toBeVisible();
    expect(screen.getByLabelText("Title")).toBeDisabled();
    expect(screen.getByLabelText("Amount")).toBeDisabled();
    const columns = document.querySelector("[data-layout-kind='columns']");
    expect(columns).toHaveClass("grid-cols-1");
    expect(columns).toHaveClass("md:grid-cols-2");
  });
});
