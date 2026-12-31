"use client";

import { Suspense, use } from "react";

import { ApplicationDetail } from "@/components/applications/application-detail";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function ApplicationDetailRoute({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string }>;
}) {
  const { organizationId, applicationId } = use(params);
  return (
    <OrganizationShell title="Application" wide>
      <RequireSession requireCompletedMfa>
        {() => <ApplicationDetail organizationId={organizationId} applicationId={applicationId} />}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function ApplicationDetailPage({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading application…</p>}>
      <ApplicationDetailRoute params={params} />
    </Suspense>
  );
}
