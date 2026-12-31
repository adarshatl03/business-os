import { ResetPasswordForm } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";

export default function ResetPasswordPage() {
  return (
    <IdentityShell title="Reset password">
      <p className="text-sm leading-6 text-zinc-700">
        A successful reset signs the account out of every device. Sign in with the new password.
      </p>
      <ResetPasswordForm />
    </IdentityShell>
  );
}
