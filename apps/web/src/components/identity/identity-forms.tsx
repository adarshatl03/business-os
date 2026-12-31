"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormAlert, FormStatus } from "@/components/identity/identity-shell";
import { Button, TextField } from "@/components/ui/form-controls";
import {
  IdentityApiError,
  confirmMfa,
  enrollMfa,
  loginAccount,
  logoutAccount,
  logoutAllSessions,
  registerAccount,
  requestPasswordReset,
  resendVerification,
  resetPassword,
  verifyEmail,
  verifyMfa,
  type SessionResponse,
} from "@/lib/identity-api";

const emailPasswordSchema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(8, "Use at least 8 characters."),
});

const emailSchema = z.object({
  email: z.email("Enter a valid email address."),
});

const tokenSchema = z.object({
  token: z.string().min(8, "Enter the token from your email."),
});

const resetSchema = z.object({
  token: z.string().min(8, "Enter the token from your email."),
  password: z.string().min(8, "Use at least 8 characters."),
});

function fieldMessage(error: unknown): string {
  if (error instanceof IdentityApiError) {
    return error.fields[0]?.message ?? error.message;
  }
  return "The request could not be completed.";
}

export function SignUpForm() {
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof emailPasswordSchema>>({
    resolver: zodResolver(emailPasswordSchema),
    defaultValues: { email: "", password: "" },
  });

  return (
    <form
      className="flex flex-col gap-4"
      noValidate
      onSubmit={form.handleSubmit(async (values) => {
        setError(null);
        setStatus(null);
        try {
          const result = await registerAccount(values);
          setStatus(result.message);
        } catch (caught) {
          setError(fieldMessage(caught));
        }
      })}
    >
      <FormAlert message={error} />
      <FormStatus message={status} />
      <TextField
        label="Email"
        type="email"
        autoComplete="email"
        error={form.formState.errors.email?.message}
        {...form.register("email")}
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="new-password"
        error={form.formState.errors.password?.message}
        {...form.register("password")}
      />
      <Button type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Creating account…" : "Create account"}
      </Button>
      <p className="text-sm text-zinc-700">
        Already verified? <Link href="/sign-in">Sign in</Link>
      </p>
    </form>
  );
}

export function VerifyEmailForm() {
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof tokenSchema>>({
    resolver: zodResolver(tokenSchema),
    defaultValues: { token: "" },
  });
  const resendForm = useForm<z.infer<typeof emailSchema>>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: "" },
  });

  return (
    <div className="flex flex-col gap-8">
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={form.handleSubmit(async (values) => {
          setError(null);
          setStatus(null);
          try {
            await verifyEmail(values);
            setStatus("Email verified. You can sign in.");
          } catch (caught) {
            setError(fieldMessage(caught));
          }
        })}
      >
        <FormAlert message={error} />
        <FormStatus message={status} />
        <TextField
          label="Verification token"
          autoComplete="one-time-code"
          error={form.formState.errors.token?.message}
          {...form.register("token")}
        />
        <Button type="submit" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? "Verifying…" : "Verify email"}
        </Button>
      </form>
      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={resendForm.handleSubmit(async (values) => {
          setError(null);
          try {
            const result = await resendVerification(values);
            setStatus(result.message);
          } catch (caught) {
            setError(fieldMessage(caught));
          }
        })}
      >
        <TextField
          label="Email for a new token"
          type="email"
          autoComplete="email"
          error={resendForm.formState.errors.email?.message}
          {...resendForm.register("email")}
        />
        <Button type="submit" disabled={resendForm.formState.isSubmitting}>
          {resendForm.formState.isSubmitting ? "Sending…" : "Resend verification"}
        </Button>
      </form>
    </div>
  );
}

export function SignInForm() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof emailPasswordSchema>>({
    resolver: zodResolver(emailPasswordSchema),
    defaultValues: { email: "", password: "" },
  });

  return (
    <form
      className="flex flex-col gap-4"
      noValidate
      onSubmit={form.handleSubmit(async (values) => {
        setError(null);
        try {
          const result = await loginAccount(values);
          if (result.status === "mfa_required") {
            sessionStorage.setItem("businessos.mfaChallenge", result.challenge);
            router.replace("/mfa");
            return;
          }
          router.replace("/account");
        } catch (caught) {
          setError(fieldMessage(caught));
        }
      })}
    >
      <FormAlert message={error} />
      <TextField
        label="Email"
        type="email"
        autoComplete="username"
        error={form.formState.errors.email?.message}
        {...form.register("email")}
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="current-password"
        error={form.formState.errors.password?.message}
        {...form.register("password")}
      />
      <Button type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Signing in…" : "Sign in"}
      </Button>
      <p className="text-sm text-zinc-700">
        <Link href="/forgot-password">Forgot password</Link>
        {" · "}
        <Link href="/sign-up">Create account</Link>
      </p>
    </form>
  );
}

export function ForgotPasswordForm() {
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof emailSchema>>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: "" },
  });

  return (
    <form
      className="flex flex-col gap-4"
      noValidate
      onSubmit={form.handleSubmit(async (values) => {
        setError(null);
        setStatus(null);
        try {
          const result = await requestPasswordReset(values);
          setStatus(result.message);
        } catch (caught) {
          setError(fieldMessage(caught));
        }
      })}
    >
      <FormAlert message={error} />
      <FormStatus message={status} />
      <TextField
        label="Email"
        type="email"
        autoComplete="email"
        error={form.formState.errors.email?.message}
        {...form.register("email")}
      />
      <Button type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Sending…" : "Send reset email"}
      </Button>
      <p className="text-sm text-zinc-700">
        Have a token? <Link href="/reset-password">Reset password</Link>
      </p>
    </form>
  );
}

export function ResetPasswordForm() {
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<z.infer<typeof resetSchema>>({
    resolver: zodResolver(resetSchema),
    defaultValues: { token: "", password: "" },
  });

  return (
    <form
      className="flex flex-col gap-4"
      noValidate
      onSubmit={form.handleSubmit(async (values) => {
        setError(null);
        setStatus(null);
        try {
          const result = await resetPassword(values);
          setStatus(result.message);
        } catch (caught) {
          setError(fieldMessage(caught));
        }
      })}
    >
      <FormAlert message={error} />
      <FormStatus message={status} />
      <TextField
        label="Reset token"
        autoComplete="one-time-code"
        error={form.formState.errors.token?.message}
        {...form.register("token")}
      />
      <TextField
        label="New password"
        type="password"
        autoComplete="new-password"
        error={form.formState.errors.password?.message}
        {...form.register("password")}
      />
      <Button type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Updating…" : "Update password"}
      </Button>
      <p className="text-sm text-zinc-700">
        <Link href="/sign-in">Sign in</Link>
      </p>
    </form>
  );
}

export function MfaVerifyForm() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<{ code: string }>({
    defaultValues: { code: "" },
  });

  return (
    <form
      className="flex flex-col gap-4"
      noValidate
      onSubmit={form.handleSubmit(async (values) => {
        setError(null);
        const challenge = sessionStorage.getItem("businessos.mfaChallenge");
        if (!challenge) {
          setError("Sign in again to continue MFA.");
          return;
        }
        try {
          await verifyMfa({ challenge, code: values.code });
          sessionStorage.removeItem("businessos.mfaChallenge");
          router.replace("/account");
        } catch (caught) {
          setError(fieldMessage(caught));
        }
      })}
    >
      <FormAlert message={error} />
      <TextField
        label="Authentication code"
        autoComplete="one-time-code"
        {...form.register("code", { required: true, minLength: 6 })}
      />
      <Button type="submit" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Verifying…" : "Verify code"}
      </Button>
    </form>
  );
}

function MfaEnrollPanel() {
  const [secret, setSecret] = useState<string | null>(null);
  const [otpauthUrl, setOtpauthUrl] = useState<string | null>(null);
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<{ code: string }>({ defaultValues: { code: "" } });

  return (
    <div className="flex flex-col gap-3 rounded border border-zinc-200 p-4">
      <p className="text-sm text-zinc-700">
        Privileged accounts must enable MFA before organization or operator access. Enroll an
        authenticator app, then store the recovery codes.
      </p>
      <FormAlert message={error} />
      {!secret ? (
        <Button
          type="button"
          onClick={async () => {
            setError(null);
            try {
              const result = await enrollMfa();
              setSecret(result.secret);
              setOtpauthUrl(result.otpauthUrl);
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          }}
        >
          Start MFA enrollment
        </Button>
      ) : (
        <form
          className="flex flex-col gap-3"
          noValidate
          onSubmit={form.handleSubmit(async (values) => {
            setError(null);
            try {
              const result = await confirmMfa({ code: values.code });
              setRecoveryCodes(result.recoveryCodes);
            } catch (caught) {
              setError(fieldMessage(caught));
            }
          })}
        >
          <p className="break-all text-sm">
            Secret: <span className="font-mono">{secret}</span>
          </p>
          {otpauthUrl ? <p className="break-all text-sm">{otpauthUrl}</p> : null}
          <TextField
            label="Authenticator code"
            autoComplete="one-time-code"
            {...form.register("code")}
          />
          <Button type="submit" disabled={form.formState.isSubmitting}>
            Confirm MFA
          </Button>
        </form>
      )}
      {recoveryCodes ? (
        <div>
          <p className="text-sm font-medium">Recovery codes</p>
          <ul className="list-disc pl-5 text-sm">
            {recoveryCodes.map((code) => (
              <li key={code} className="font-mono">
                {code}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

export function AccountPanel({ session }: { session: SessionResponse }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<"logout" | "logout-all" | null>(null);

  async function run(action: "logout" | "logout-all") {
    setError(null);
    setPending(action);
    try {
      if (action === "logout") {
        await logoutAccount();
      } else {
        await logoutAllSessions();
      }
      router.replace("/sign-in");
    } catch (caught) {
      setError(fieldMessage(caught));
      setPending(null);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <FormAlert message={error} />
      <dl className="grid gap-2 text-sm">
        <div>
          <dt className="font-medium">Email</dt>
          <dd>{session.user.email}</dd>
        </div>
        <div>
          <dt className="font-medium">Account state</dt>
          <dd>{session.user.state}</dd>
        </div>
        <div>
          <dt className="font-medium">MFA</dt>
          <dd>{session.user.mfaEnabled ? "Enabled" : "Not enabled"}</dd>
        </div>
      </dl>
      {session.user.mfaEnrollmentRequired ? <MfaEnrollPanel /> : null}
      <Button type="button" disabled={pending !== null} onClick={() => run("logout")}>
        {pending === "logout" ? "Signing out…" : "Sign out"}
      </Button>
      <Button type="button" disabled={pending !== null} onClick={() => run("logout-all")}>
        {pending === "logout-all" ? "Signing out everywhere…" : "Sign out of all devices"}
      </Button>
    </div>
  );
}
