"use client";

import { Suspense, use } from "react";

import { ApplicationLauncher } from "@/components/applications/application-launcher";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function AppsRoute({ params }: { params: Promise<{ organizationId: string }> }) {
  const { organizationId } = use(params);
  return (
    <OrganizationShell title="Published applications" wide>
      <RequireSession requireCompletedMfa>
        {() => <ApplicationLauncher organizationId={organizationId} />}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function PublishedApplicationsPage({
  params,
}: {
  params: Promise<{ organizationId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading published applications…</p>}>
      <AppsRoute params={params} />
    </Suspense>
  );
}
