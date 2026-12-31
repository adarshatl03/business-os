import { describe, expect, it } from "vitest";

import { IdentityApiError } from "./identity-api";
import { mapRecordFormErrors } from "./record-form-errors";

const titleId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1";
const hiddenId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2";

describe("record form error mapping", () => {
  it("maps visible field errors and omits hidden field IDs", () => {
    const error = new IdentityApiError(400, {
      error: {
        code: "VALIDATION_FAILED",
        message: "Please correct the highlighted fields.",
        requestId: "web",
        fields: [
          { fieldId: titleId, message: "This field is required." },
          { fieldId: hiddenId, message: "Hidden value is invalid." },
        ],
      },
    });
    expect(mapRecordFormErrors(error, [titleId])).toEqual({
      fieldErrors: { [titleId]: "This field is required." },
      formError: "Please correct the highlighted fields.",
    });
  });

  it("maps conflict codes to form errors", () => {
    const error = new IdentityApiError(409, {
      error: {
        code: "RECORD_VERSION_CONFLICT",
        message: "The record version is stale.",
        requestId: "web",
      },
    });
    expect(mapRecordFormErrors(error, [titleId])).toEqual({
      fieldErrors: {},
      formError: "This record changed. Reload and try again.",
    });
  });
});
