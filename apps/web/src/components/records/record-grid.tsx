"use client";

import Link from "next/link";

export type RecordGridColumn = {
  fieldId: string;
  label: string;
};

export type RecordGridRow = {
  id: string;
  data: Record<string, unknown>;
};

export function formatRecordCell(value: unknown): string {
  if (value === undefined || value === null || value === "") {
    return "—";
  }
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map((item) => formatRecordCell(item)).join(", ");
  }
  return JSON.stringify(value);
}

export function RecordGrid({
  columns,
  rows,
  recordHref,
}: {
  columns: RecordGridColumn[];
  rows: RecordGridRow[];
  recordHref: (recordId: string) => string;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full border-collapse text-left text-sm">
        <caption className="mb-2 text-left text-sm">Records</caption>
        <thead>
          <tr>
            <th className="border-b border-zinc-200 px-2 py-2 font-medium">Record</th>
            {columns.map((column) => (
              <th key={column.fieldId} className="border-b border-zinc-200 px-2 py-2 font-medium">
                {column.label || column.fieldId}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td className="border-b border-zinc-100 px-2 py-2">
                <Link className="underline" href={recordHref(row.id)}>
                  Open
                </Link>
              </td>
              {columns.map((column) => (
                <td key={column.fieldId} className="border-b border-zinc-100 px-2 py-2">
                  {formatRecordCell(row.data[column.fieldId])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
