"use client";

import { Suspense, use } from "react";

import { ApplicationRuntime } from "@/components/applications/application-runtime";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function RuntimeRoute({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string }>;
}) {
  const { organizationId, applicationId } = use(params);
  return (
    <OrganizationShell title="Application" wide>
      <RequireSession requireCompletedMfa>
        {() => <ApplicationRuntime organizationId={organizationId} applicationId={applicationId} />}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function RuntimeApplicationPage({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading application…</p>}>
      <RuntimeRoute params={params} />
    </Suspense>
  );
}
