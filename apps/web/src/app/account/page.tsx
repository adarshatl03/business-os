"use client";

import { AccountPanel } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";
import { RequireSession } from "@/components/identity/require-session";

export default function AccountPage() {
  return (
    <IdentityShell title="Account">
      <RequireSession>{(session) => <AccountPanel session={session} />}</RequireSession>
    </IdentityShell>
  );
}
