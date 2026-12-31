"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { getSession, type SessionResponse } from "@/lib/identity-api";

export function RequireSession({
  children,
  requireCompletedMfa = false,
}: {
  children: (session: SessionResponse) => ReactNode;
  requireCompletedMfa?: boolean;
}) {
  const router = useRouter();
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getSession()
      .then((value) => {
        if (cancelled) {
          return;
        }
        if (requireCompletedMfa && value.user.mfaEnrollmentRequired) {
          router.replace("/account");
          return;
        }
        setSession(value);
      })
      .catch(() => {
        if (!cancelled) {
          setError("Sign in to continue.");
          router.replace("/sign-in");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [requireCompletedMfa, router]);

  if (error) {
    return (
      <p className="text-sm text-zinc-700" role="status">
        {error}
      </p>
    );
  }
  if (!session) {
    return (
      <p className="text-sm text-zinc-700" role="status">
        Checking session…
      </p>
    );
  }
  return <>{children(session)}</>;
}
