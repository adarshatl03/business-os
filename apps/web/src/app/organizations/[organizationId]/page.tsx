"use client";

import { Suspense, use } from "react";

import { RequireSession } from "@/components/identity/require-session";
import { OrganizationDetail } from "@/components/organizations/organization-detail";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function OrganizationDetailRoute({ params }: { params: Promise<{ organizationId: string }> }) {
  const { organizationId } = use(params);
  return (
    <OrganizationShell title="Organization">
      <RequireSession requireCompletedMfa>
        {(session) => (
          <OrganizationDetail organizationId={organizationId} sessionUser={session.user} />
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function OrganizationDetailPage({
  params,
}: {
  params: Promise<{ organizationId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading organization…</p>}>
      <OrganizationDetailRoute params={params} />
    </Suspense>
  );
}
