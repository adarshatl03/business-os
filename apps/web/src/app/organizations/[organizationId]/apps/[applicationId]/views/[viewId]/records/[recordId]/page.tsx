"use client";

import { Suspense, use } from "react";

import { ApplicationRuntime } from "@/components/applications/application-runtime";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";
import { RecordFormScreen } from "@/components/records/record-screens";

function ViewRecordRoute({
  params,
}: {
  params: Promise<{
    organizationId: string;
    applicationId: string;
    viewId: string;
    recordId: string;
  }>;
}) {
  const { organizationId, applicationId, viewId, recordId } = use(params);
  return (
    <OrganizationShell title="Record" wide>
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
              recordId={recordId}
              mode="view"
            />
          </div>
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function ViewRecordPage({
  params,
}: {
  params: Promise<{
    organizationId: string;
    applicationId: string;
    viewId: string;
    recordId: string;
  }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading record…</p>}>
      <ViewRecordRoute params={params} />
    </Suspense>
  );
}
