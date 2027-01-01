"use client";

import { Suspense, use } from "react";

import { ApplicationRuntime } from "@/components/applications/application-runtime";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";
import { RecordFormScreen } from "@/components/records/record-screens";

function EditEntityRecordRoute({
  params,
}: {
  params: Promise<{
    organizationId: string;
    applicationId: string;
    entityId: string;
    recordId: string;
  }>;
}) {
  const { organizationId, applicationId, entityId, recordId } = use(params);
  return (
    <OrganizationShell title="Edit record" wide>
      <RequireSession requireCompletedMfa>
        {() => (
          <div className="flex flex-col gap-8">
            <ApplicationRuntime
              organizationId={organizationId}
              applicationId={applicationId}
              entityId={entityId}
              showList={false}
            />
            <RecordFormScreen
              organizationId={organizationId}
              applicationId={applicationId}
              entityId={entityId}
              recordId={recordId}
              mode="edit"
            />
          </div>
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function EditEntityRecordPage({
  params,
}: {
  params: Promise<{
    organizationId: string;
    applicationId: string;
    entityId: string;
    recordId: string;
  }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading form…</p>}>
      <EditEntityRecordRoute params={params} />
    </Suspense>
  );
}
