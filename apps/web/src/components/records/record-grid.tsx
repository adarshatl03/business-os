"use client";

import Link from "next/link";

export type RecordGridLookup = {
  id: string;
  label: string | null;
  missing: boolean;
};

export type RecordGridField = {
  fieldType: string;
  configuration?: Record<string, unknown>;
  options?: Array<{ id: string; label: string }>;
};

export type RecordGridColumn = {
  fieldId: string;
  label: string;
  sortable?: boolean;
  field?: RecordGridField;
};

export type RecordGridRow = {
  id: string;
  recordVersion?: number;
  data: Record<string, unknown>;
  lookups?: Record<string, RecordGridLookup>;
};

const LOOKUP_TYPES = new Set(["lookup", "user", "created_by", "updated_by"]);
const CHOICE_TYPES = new Set(["dropdown", "radio"]);
const MULTI_TYPES = new Set(["checkbox_group", "multi_select"]);
export const MAX_BULK_SELECTION = 50;

export function formatRecordCell(
  value: unknown,
  field?: RecordGridField,
  lookup?: RecordGridLookup,
): string {
  if (value === undefined || value === null || value === "") {
    return "—";
  }
  const fieldType = field?.fieldType ?? "";
  if (LOOKUP_TYPES.has(fieldType)) {
    if (!lookup || lookup.missing || !lookup.label) {
      return "Unavailable lookup";
    }
    return lookup.label;
  }
  if (fieldType === "boolean") {
    if (value === true) {
      return "True";
    }
    if (value === false) {
      return "False";
    }
  }
  if (fieldType === "percentage" && (typeof value === "string" || typeof value === "number")) {
    return `${value}%`;
  }
  if (fieldType === "currency" && (typeof value === "string" || typeof value === "number")) {
    const currency = field?.configuration?.currency;
    return typeof currency === "string" && currency ? `${value} ${currency}` : String(value);
  }
  if (CHOICE_TYPES.has(fieldType) && typeof value === "string") {
    return optionLabel(field, value);
  }
  if (MULTI_TYPES.has(fieldType) && Array.isArray(value)) {
    return value
      .map((item) => (typeof item === "string" ? optionLabel(field, item) : String(item)))
      .join(", ");
  }
  if (fieldType === "attachment" && Array.isArray(value)) {
    return value.length === 1 ? "1 file" : `${value.length} files`;
  }
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map((item) => formatRecordCell(item)).join(", ");
  }
  return JSON.stringify(value);
}

function optionLabel(field: RecordGridField | undefined, optionId: string): string {
  const match = field?.options?.find((option) => option.id === optionId);
  return match?.label || optionId;
}

export function RecordGrid({
  columns,
  rows,
  recordHref,
  editHref,
  sortFieldId,
  sortDirection,
  onSort,
  selectedIds,
  onToggleSelect,
  onToggleSelectAll,
  onDelete,
}: {
  columns: RecordGridColumn[];
  rows: RecordGridRow[];
  recordHref: (recordId: string) => string;
  editHref?: (recordId: string) => string;
  sortFieldId?: string;
  sortDirection?: "asc" | "desc";
  onSort?: (fieldId: string) => void;
  selectedIds?: string[];
  onToggleSelect?: (recordId: string) => void;
  onToggleSelectAll?: () => void;
  onDelete?: (recordId: string) => void;
}) {
  const selectable = Boolean(onToggleSelect);
  const selected = new Set(selectedIds ?? []);
  const allSelected = rows.length > 0 && rows.every((row) => selected.has(row.id));
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full border-collapse text-left text-sm">
        <caption className="mb-2 text-left text-sm">Records</caption>
        <thead>
          <tr>
            {selectable ? (
              <th className="border-b border-zinc-200 px-2 py-2 font-medium">
                <input
                  type="checkbox"
                  aria-label="Select all records on this page"
                  checked={allSelected}
                  onChange={() => onToggleSelectAll?.()}
                />
              </th>
            ) : null}
            <th className="border-b border-zinc-200 px-2 py-2 font-medium">Record</th>
            {columns.map((column) => {
              const sorted = sortFieldId === column.fieldId;
              const ariaSort = sorted
                ? sortDirection === "desc"
                  ? "descending"
                  : "ascending"
                : "none";
              return (
                <th
                  key={column.fieldId}
                  className="border-b border-zinc-200 px-2 py-2 font-medium"
                  aria-sort={column.sortable && onSort ? ariaSort : undefined}
                >
                  {column.sortable && onSort ? (
                    <button
                      type="button"
                      className="underline"
                      onClick={() => onSort(column.fieldId)}
                    >
                      {column.label || column.fieldId}
                      {sorted ? (sortDirection === "desc" ? " ↓" : " ↑") : ""}
                    </button>
                  ) : (
                    column.label || column.fieldId
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              {selectable ? (
                <td className="border-b border-zinc-100 px-2 py-2">
                  <input
                    type="checkbox"
                    aria-label={`Select record ${row.id}`}
                    checked={selected.has(row.id)}
                    onChange={() => onToggleSelect?.(row.id)}
                  />
                </td>
              ) : null}
              <td className="border-b border-zinc-100 px-2 py-2">
                <div className="flex flex-wrap gap-3">
                  <Link className="underline" href={recordHref(row.id)}>
                    Open
                  </Link>
                  {editHref ? (
                    <Link className="underline" href={editHref(row.id)}>
                      Edit
                    </Link>
                  ) : null}
                  {onDelete ? (
                    <button type="button" className="underline" onClick={() => onDelete(row.id)}>
                      Delete
                    </button>
                  ) : null}
                </div>
              </td>
              {columns.map((column) => (
                <td key={column.fieldId} className="border-b border-zinc-100 px-2 py-2">
                  {formatRecordCell(
                    row.data[column.fieldId],
                    column.field,
                    row.lookups?.[column.fieldId],
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
