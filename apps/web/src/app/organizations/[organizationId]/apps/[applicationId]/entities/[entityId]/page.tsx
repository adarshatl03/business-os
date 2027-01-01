"use client";

import { Suspense, use } from "react";

import { ApplicationRuntime } from "@/components/applications/application-runtime";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function RuntimeEntityRoute({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; entityId: string }>;
}) {
  const { organizationId, applicationId, entityId } = use(params);
  return (
    <OrganizationShell title="Application" wide>
      <RequireSession requireCompletedMfa>
        {() => (
          <ApplicationRuntime
            organizationId={organizationId}
            applicationId={applicationId}
            entityId={entityId}
          />
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function RuntimeEntityPage({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; entityId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading application…</p>}>
      <RuntimeEntityRoute params={params} />
    </Suspense>
  );
}
