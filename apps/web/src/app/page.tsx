import { Suspense } from "react";

import { AdapterPreview } from "@/components/adapter-preview";
import { RecordTablePreview } from "@/components/record-table-preview";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">BusinessOS</h1>
      <p className="text-base leading-7 text-zinc-700">
        Engineering baseline is initialized. This screen is a synthetic shell, not a
        working purchase workflow. Controls come from the internal FormixUI-compatible
        adapter. The public FormixUI 0.0.8 package is not vendored.
      </p>
      <AdapterPreview />
      <Suspense fallback={<p className="text-sm text-zinc-600">Loading table…</p>}>
        <RecordTablePreview />
      </Suspense>
    </main>
  );
}
