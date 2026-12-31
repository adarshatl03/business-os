"use client";

import { Suspense, use } from "react";

import { ApplicationHome } from "@/components/applications/application-home";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function ApplicationsRoute({ params }: { params: Promise<{ organizationId: string }> }) {
  const { organizationId } = use(params);
  return (
    <OrganizationShell title="Applications" wide>
      <RequireSession requireCompletedMfa>
        {() => <ApplicationHome organizationId={organizationId} />}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function ApplicationsPage({
  params,
}: {
  params: Promise<{ organizationId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading applications…</p>}>
      <ApplicationsRoute params={params} />
    </Suspense>
  );
}
