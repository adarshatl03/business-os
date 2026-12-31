"use client";

import { OrganizationHome } from "@/components/organizations/organization-home";
import { OrganizationShell } from "@/components/organizations/organization-shell";
import { RequireSession } from "@/components/identity/require-session";

export default function OrganizationsPage() {
  return (
    <OrganizationShell title="Organizations">
      <RequireSession requireCompletedMfa>{() => <OrganizationHome />}</RequireSession>
    </OrganizationShell>
  );
}
