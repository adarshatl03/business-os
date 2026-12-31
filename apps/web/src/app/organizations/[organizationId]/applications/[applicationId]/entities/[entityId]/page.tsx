"use client";

import { Suspense, use } from "react";

import { EntityEditor } from "@/components/applications/entity-editor";
import { RequireSession } from "@/components/identity/require-session";
import { OrganizationShell } from "@/components/organizations/organization-shell";

function EntityEditorRoute({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; entityId: string }>;
}) {
  const { organizationId, applicationId, entityId } = use(params);
  return (
    <OrganizationShell title="Entity editor" wide>
      <RequireSession requireCompletedMfa>
        {() => (
          <EntityEditor
            organizationId={organizationId}
            applicationId={applicationId}
            entityId={entityId}
          />
        )}
      </RequireSession>
    </OrganizationShell>
  );
}

export default function EntityEditorPage({
  params,
}: {
  params: Promise<{ organizationId: string; applicationId: string; entityId: string }>;
}) {
  return (
    <Suspense fallback={<p className="px-6 py-16 text-sm">Loading entity…</p>}>
      <EntityEditorRoute params={params} />
    </Suspense>
  );
}
