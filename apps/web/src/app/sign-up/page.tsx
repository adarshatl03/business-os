import { SignUpForm } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";

export default function SignUpPage() {
  return (
    <IdentityShell title="Create account">
      <p className="text-sm leading-6 text-zinc-700">
        Register with a work email. We send a verification token before the account can sign in.
      </p>
      <SignUpForm />
    </IdentityShell>
  );
}
