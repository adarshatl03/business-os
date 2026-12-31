"use client";

import { AcceptInvitationForm } from "@/components/organizations/accept-invitation-form";
import { OrganizationShell } from "@/components/organizations/organization-shell";
import { RequireSession } from "@/components/identity/require-session";

export default function AcceptInvitationPage() {
  return (
    <OrganizationShell title="Accept invitation">
      <RequireSession requireCompletedMfa>{() => <AcceptInvitationForm />}</RequireSession>
    </OrganizationShell>
  );
}
