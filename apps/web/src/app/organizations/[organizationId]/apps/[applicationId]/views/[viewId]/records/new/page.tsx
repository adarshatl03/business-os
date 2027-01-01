"use client";

import { Suspense, use } from "react";

import { ApplicationRuntime } from "@/components/applications/application-runtime";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";
import { RecordFormScreen } from "@/components/records/record-screens";

function CreateViewRecordRoute({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; viewId: string }>;
}) {
  const { organizationId, applicationId, viewId } = use(params);
  return (
    <OrganizationShell title="Create record" wide>
      <RequireSession requireCompletedMfa>
        {() => (
          <div className="flex flex-col gap-8">
            <ApplicationRuntime
              organizationId={organizationId}
              applicationId={applicationId}
              viewId={viewId}
              showList={false}
            />
            <RecordFormScreen
              organizationId={organizationId}
              applicationId={applicationId}
              viewId={viewId}
              mode="create"
            />
          </div>
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function CreateViewRecordPage({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; viewId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading form…</p>}>
      <CreateViewRecordRoute params={params} />
    </Suspense>
  );
}
