import { VerifyEmailForm } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";

export default function VerifyEmailPage() {
  return (
    <IdentityShell title="Verify email">
      <p className="text-sm leading-6 text-zinc-700">
        Paste the verification token from the email. Expired or reused tokens are rejected.
      </p>
      <VerifyEmailForm />
    </IdentityShell>
  );
}
