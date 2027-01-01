"use client";

import { Button } from "@/components/ui/form-controls";
import {
  RECORD_PAGE_SIZE_OPTIONS,
  isFilterableField,
  type QueryableField,
  type RecordListQueryState,
} from "@/lib/record-list-query";

export function RecordListControls({
  fields,
  availableColumns,
  draft,
  filterError,
  columnError,
  onDraftChange,
  onApply,
  onReset,
}: {
  fields: QueryableField[];
  availableColumns: Array<{ fieldId: string; label: string }>;
  draft: RecordListQueryState;
  filterError: string | null;
  columnError: string | null;
  onDraftChange: (next: RecordListQueryState) => void;
  onApply: () => void;
  onReset: () => void;
}) {
  const filterable = fields.filter(isFilterableField);
  const selectedIds =
    draft.columnIds.length > 0
      ? new Set(draft.columnIds)
      : new Set(availableColumns.map((column) => column.fieldId));
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        onApply();
      }}
    >
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm">
          Search
          <input
            className="rounded border border-zinc-300 px-3 py-2"
            value={draft.search}
            maxLength={200}
            onChange={(event) => onDraftChange({ ...draft, search: event.target.value })}
          />
        </label>
        <label className="flex min-w-40 flex-col gap-1 text-sm">
          Filter field
          <select
            className="rounded border border-zinc-300 px-3 py-2"
            value={draft.filterFieldId}
            onChange={(event) =>
              onDraftChange({ ...draft, filterFieldId: event.target.value, filterValue: "" })
            }
          >
            <option value="">None</option>
            {filterable.map((field) => (
              <option key={field.id} value={field.id}>
                {field.label || field.id}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-40 flex-1 flex-col gap-1 text-sm">
          Filter value
          {draft.filterFieldId &&
          fields.find((field) => field.id === draft.filterFieldId)?.fieldType === "boolean" ? (
            <select
              className="rounded border border-zinc-300 px-3 py-2"
              value={draft.filterValue}
              onChange={(event) => onDraftChange({ ...draft, filterValue: event.target.value })}
            >
              <option value="">Choose</option>
              <option value="true">True</option>
              <option value="false">False</option>
            </select>
          ) : (
            <input
              className="rounded border border-zinc-300 px-3 py-2"
              value={draft.filterValue}
              onChange={(event) => onDraftChange({ ...draft, filterValue: event.target.value })}
            />
          )}
        </label>
        <label className="flex flex-col gap-1 text-sm">
          Page size
          <select
            className="rounded border border-zinc-300 px-3 py-2"
            value={String(draft.pageSize)}
            onChange={(event) =>
              onDraftChange({ ...draft, pageSize: Number(event.target.value), cursor: "" })
            }
          >
            {RECORD_PAGE_SIZE_OPTIONS.map((size) => (
              <option key={size} value={size}>
                {size}
              </option>
            ))}
          </select>
        </label>
      </div>
      <fieldset className="flex flex-col gap-2">
        <legend className="text-sm font-medium">Columns</legend>
        <div className="flex flex-wrap gap-3">
          {availableColumns.map((column) => {
            const checked = selectedIds.has(column.fieldId);
            return (
              <label key={column.fieldId} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => {
                    const nextIds = availableColumns
                      .map((item) => item.fieldId)
                      .filter((fieldId) =>
                        fieldId === column.fieldId ? !checked : selectedIds.has(fieldId),
                      );
                    if (nextIds.length === 0) {
                      return;
                    }
                    onDraftChange({ ...draft, columnIds: nextIds, cursor: "" });
                  }}
                />
                {column.label || column.fieldId}
              </label>
            );
          })}
        </div>
      </fieldset>
      {filterError ? (
        <p role="alert" className="text-sm text-red-700">
          {filterError}
        </p>
      ) : null}
      {columnError ? (
        <p role="alert" className="text-sm text-red-700">
          {columnError}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-3">
        <Button type="submit">Apply</Button>
        <button
          type="button"
          className="rounded border border-zinc-300 px-4 py-2 text-sm"
          onClick={onReset}
        >
          Reset
        </button>
      </div>
    </form>
  );
}
