import Link from "next/link";
import type { ReactNode } from "react";

export function IdentityShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex w-full max-w-md flex-1 flex-col gap-6 px-6 py-16">
      <p className="text-sm text-zinc-600">
        <Link className="underline" href="/">
          BusinessOS
        </Link>
      </p>
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      {children}
    </main>
  );
}

export function FormAlert({ message }: { message: string | null }) {
  if (!message) {
    return null;
  }
  return (
    <p
      className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800"
      role="alert"
    >
      {message}
    </p>
  );
}

export function FormStatus({ message }: { message: string | null }) {
  if (!message) {
    return null;
  }
  return (
    <p
      className="rounded border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm text-zinc-800"
      role="status"
    >
      {message}
    </p>
  );
}
