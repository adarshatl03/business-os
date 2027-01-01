"use client";

import { Button } from "@/components/ui/form-controls";
import type { SavedFilter } from "@/lib/record-api";

export function SavedFilterControls({
  filters,
  selectedId,
  name,
  nameError,
  onNameChange,
  onSave,
  onApply,
  onDelete,
}: {
  filters: SavedFilter[];
  selectedId: string;
  name: string;
  nameError: string | null;
  onNameChange: (next: string) => void;
  onSave: () => void;
  onApply: (filterId: string) => void;
  onDelete: () => void;
}) {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm">
          Saved filter
          <select
            className="rounded border border-zinc-300 px-3 py-2"
            value={selectedId}
            onChange={(event) => onApply(event.target.value)}
          >
            <option value="">None</option>
            {filters.map((filter) => (
              <option key={filter.id} value={filter.id}>
                {filter.name}
              </option>
            ))}
          </select>
        </label>
        {selectedId ? (
          <button
            type="button"
            className="rounded border border-zinc-300 px-4 py-2 text-sm"
            onClick={onDelete}
          >
            Delete saved filter
          </button>
        ) : null}
      </div>
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          onSave();
        }}
      >
        <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm">
          Saved filter name
          <input
            className="rounded border border-zinc-300 px-3 py-2"
            value={name}
            maxLength={120}
            onChange={(event) => onNameChange(event.target.value)}
          />
        </label>
        <Button type="submit">Save filter</Button>
      </form>
      {nameError ? (
        <p role="alert" className="text-sm text-red-700">
          {nameError}
        </p>
      ) : null}
    </div>
  );
}
