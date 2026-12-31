import { describe, expect, it } from "vitest";

import { buildRecordFormSchema, defaultRecordFormValues } from "./record-form-schema";

const title = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  label: "Title",
  fieldType: "text",
  required: true,
};
const amount = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2",
  label: "Amount",
  fieldType: "currency",
  required: true,
};
const email = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
  label: "Email",
  fieldType: "email",
  required: false,
};

describe("record form schema", () => {
  it("rejects missing required values and invalid formats", () => {
    const schema = buildRecordFormSchema([title, amount, email]);
    const missing = schema.safeParse({
      [title.id]: "",
      [amount.id]: "1.00",
      [email.id]: "",
    });
    expect(missing.success).toBe(false);
    expect(missing.error?.issues[0]?.message).toBe("This field is required.");

    const invalidAmount = schema.safeParse({
      [title.id]: "Paper",
      [amount.id]: "ten",
      [email.id]: "not-an-email",
    });
    expect(invalidAmount.success).toBe(false);
    expect(invalidAmount.error?.issues.map((issue) => issue.message)).toEqual(
      expect.arrayContaining(["Enter a decimal value.", "Enter a valid email address."]),
    );
  });

  it("accepts valid values and fills empty defaults", () => {
    const schema = buildRecordFormSchema([title, amount, email]);
    expect(
      schema.safeParse({
        [title.id]: "Paper",
        [amount.id]: "1.00",
        [email.id]: "buyer@example.com",
      }).success,
    ).toBe(true);
    expect(defaultRecordFormValues([title, amount])).toEqual({
      [title.id]: "",
      [amount.id]: "",
    });
  });

  it("rejects lookup values that are not UUID strings", () => {
    const vendor = {
      id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4",
      label: "Vendor",
      fieldType: "lookup",
      required: false,
    };
    const schema = buildRecordFormSchema([vendor]);
    expect(schema.safeParse({ [vendor.id]: "Acme" }).success).toBe(false);
    expect(schema.safeParse({ [vendor.id]: "33333333-3333-4333-8333-333333333333" }).success).toBe(
      true,
    );
  });
});
