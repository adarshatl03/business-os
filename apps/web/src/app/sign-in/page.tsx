import { SignInForm } from "@/components/identity/identity-forms";
import { IdentityShell } from "@/components/identity/identity-shell";

export default function SignInPage() {
  return (
    <IdentityShell title="Sign in">
      <p className="text-sm leading-6 text-zinc-700">
        Use a verified account. Failed attempts stay generic and are rate limited.
      </p>
      <SignInForm />
    </IdentityShell>
  );
}
