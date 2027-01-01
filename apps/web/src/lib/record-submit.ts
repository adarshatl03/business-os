import { IdentityApiError } from "@/lib/identity-api";
import {
  createEntityRecord,
  newRecordCreateIdempotencyKey,
  updateRecord,
  type EntityRecord,
} from "@/lib/record-api";

export type RecordCreateAttempt = {
  key: string;
  fingerprint: string;
};

export function fingerprintRecordPayload(data: Record<string, unknown>): string {
  return JSON.stringify(data);
}

export function nextCreateAttempt(
  previous: RecordCreateAttempt | null,
  data: Record<string, unknown>,
): RecordCreateAttempt {
  const fingerprint = fingerprintRecordPayload(data);
  if (previous && previous.fingerprint === fingerprint) {
    return previous;
  }
  return { key: newRecordCreateIdempotencyKey(), fingerprint };
}

export function isRetryableRecordSubmitError(error: unknown): boolean {
  if (error instanceof IdentityApiError) {
    return error.status >= 500 || error.status === 429;
  }
  return true;
}

export async function submitRecordCreate(input: {
  organizationId: string;
  entityId: string;
  schemaVersionId: string;
  data: Record<string, unknown>;
  attempt: RecordCreateAttempt;
}): Promise<EntityRecord> {
  const attempt = nextCreateAttempt(input.attempt, input.data);
  const created = await createEntityRecord(input.organizationId, input.entityId, {
    schemaVersionId: input.schemaVersionId,
    data: input.data,
    idempotencyKey: attempt.key,
  });
  return created.record;
}

export async function submitRecordUpdate(input: {
  organizationId: string;
  recordId: string;
  schemaVersionId: string;
  expectedRecordVersion: number;
  changes: Record<string, unknown>;
  unsetFieldIds?: string[];
}): Promise<EntityRecord> {
  const updated = await updateRecord(input.organizationId, input.recordId, input);
  return updated.record;
}
