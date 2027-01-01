import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { IdentityApiError } from "@/lib/identity-api";

import { RecordForm } from "./record-form";

const title = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  label: "Title",
  fieldType: "text",
  required: true,
};

describe("RecordForm", () => {
  it("shows client required errors without submitting", async () => {
    const onSubmit = vi.fn();
    render(
      <RecordForm
        fields={[title]}
        defaultValues={{ [title.id]: "" }}
        submitLabel="Check synthetic values"
        onSubmit={onSubmit}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Check synthetic values" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This field is required.");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("maps backend field errors onto the matching control", async () => {
    const onSubmit = vi.fn(async () => {
      throw new IdentityApiError(400, {
        error: {
          code: "VALIDATION_FAILED",
          message: "Please correct the highlighted fields.",
          requestId: "web",
          fields: [{ fieldId: title.id, message: "Enter a title." }],
        },
      });
    });
    render(
      <RecordForm
        fields={[title]}
        defaultValues={{ [title.id]: "Paper" }}
        submitLabel="Check synthetic values"
        onSubmit={onSubmit}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Check synthetic values" }));
    expect(await screen.findByText("Enter a title.")).toBeVisible();
    expect(screen.getByText("Please correct the highlighted fields.")).toBeVisible();
  });

  it("submits valid values from the keyboard", async () => {
    const onSubmit = vi.fn();
    render(
      <RecordForm
        fields={[title]}
        defaultValues={{ [title.id]: "Paper" }}
        submitLabel="Check synthetic values"
        onSubmit={onSubmit}
      />,
    );
    screen.getByRole("textbox", { name: /Title/ }).focus();
    await userEvent.keyboard("{Enter}");
    expect(onSubmit).toHaveBeenCalledWith({ [title.id]: "Paper" });
  });

  it("ignores a second submit while the first is in flight", async () => {
    let release: (() => void) | undefined;
    const onSubmit = vi.fn(
      () =>
        new Promise<void>((resolve) => {
          release = resolve;
        }),
    );
    render(
      <RecordForm
        fields={[title]}
        defaultValues={{ [title.id]: "Paper" }}
        submitLabel="Check synthetic values"
        onSubmit={onSubmit}
      />,
    );
    const button = screen.getByRole("button", { name: "Check synthetic values" });
    await userEvent.click(button);
    await userEvent.click(button);
    expect(onSubmit).toHaveBeenCalledTimes(1);
    release?.();
  });
});
