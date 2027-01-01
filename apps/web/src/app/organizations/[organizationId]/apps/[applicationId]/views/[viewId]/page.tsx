"use client";

import { Suspense, use } from "react";

import { ApplicationRuntime } from "@/components/applications/application-runtime";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function RuntimeViewRoute({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; viewId: string }>;
}) {
  const { organizationId, applicationId, viewId } = use(params);
  return (
    <OrganizationShell title="Application" wide>
      <RequireSession requireCompletedMfa>
        {() => (
          <ApplicationRuntime
            organizationId={organizationId}
            applicationId={applicationId}
            viewId={viewId}
          />
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function RuntimeViewPage({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; viewId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading application…</p>}>
      <RuntimeViewRoute params={params} />
    </Suspense>
  );
}
