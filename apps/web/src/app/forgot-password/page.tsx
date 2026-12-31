import { ForgotPasswordForm } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";

export default function ForgotPasswordPage() {
  return (
    <IdentityShell title="Forgot password">
      <p className="text-sm leading-6 text-zinc-700">
        If the account exists, we send a reset token. The response does not reveal whether the email
        is registered.
      </p>
      <ForgotPasswordForm />
    </IdentityShell>
  );
}
