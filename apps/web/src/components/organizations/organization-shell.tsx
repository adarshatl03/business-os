import Link from "next/link";
import type { ReactNode } from "react";

export function OrganizationShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 px-6 py-16">
      <nav aria-label="Organization" className="flex flex-wrap gap-4 text-sm">
        <Link className="underline" href="/">
          BusinessOS
        </Link>
        <Link className="underline" href="/organizations">
          Organizations
        </Link>
        <Link className="underline" href="/account">
          Account
        </Link>
      </nav>
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      {children}
    </main>
  );
}
