import { MfaVerifyForm } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";

export default function MfaPage() {
  return (
    <IdentityShell title="Two-factor authentication">
      <p className="text-sm leading-6 text-zinc-700">
        Enter the authenticator code or a single-use recovery code. The password step alone does not
        create a session.
      </p>
      <MfaVerifyForm />
    </IdentityShell>
  );
}
