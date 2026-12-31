"use client";

import { useEffect, useId, useState } from "react";

import { Button } from "@/components/ui/form-controls";
import { searchRecordLookups, searchUserLookups, type LookupItem } from "@/lib/lookup-api";

export type LookupDisplay = {
  id: string;
  label: string | null;
  missing: boolean;
};

export type LookupAccess = "search" | "isolated";

const UNAVAILABLE_LOOKUP = "Unavailable lookup";
const ISOLATED_LOOKUP = "Lookup search is unavailable in draft preview.";

function displayLabel(item: LookupItem | LookupDisplay | null, value: string): string {
  if (!value) {
    return "Select";
  }
  if (!item || item.missing || !item.label) {
    return UNAVAILABLE_LOOKUP;
  }
  return item.label;
}

export function LookupSelector({
  fieldId,
  label,
  fieldType,
  required,
  error,
  disabled,
  value,
  organizationId,
  targetEntityId,
  lookupAccess = "isolated",
  lookupDisplay,
  onChange,
}: {
  fieldId: string;
  label: string;
  fieldType: "lookup" | "user";
  required?: boolean;
  error?: string;
  disabled?: boolean;
  value?: unknown;
  organizationId?: string;
  targetEntityId?: string;
  lookupAccess?: LookupAccess;
  lookupDisplay?: LookupDisplay;
  onChange?: (value: unknown) => void;
}) {
  const listId = useId();
  const selected = typeof value === "string" ? value : "";
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<LookupItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const canSearch =
    lookupAccess === "search" &&
    Boolean(organizationId) &&
    (fieldType === "user" || Boolean(targetEntityId));
  const searchKey = `${organizationId ?? ""}:${fieldType}:${targetEntityId ?? ""}:${search}`;
  const loading = (canSearch && loadedKey !== searchKey) || loadingMore;
  const visibleError = loadedKey === searchKey ? loadError : null;
  const selectedItem =
    items.find((item) => item.id === selected) ??
    (lookupDisplay && lookupDisplay.id === selected ? lookupDisplay : null);

  useEffect(() => {
    if (!canSearch || !organizationId) {
      return;
    }
    let cancelled = false;
    const request =
      fieldType === "user"
        ? searchUserLookups(organizationId, search)
        : searchRecordLookups(organizationId, targetEntityId ?? "", search);
    request
      .then((result) => {
        if (!cancelled) {
          setItems(result.items);
          setNextCursor(result.nextCursor);
          setLoadError(null);
          setLoadedKey(searchKey);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setItems([]);
          setNextCursor(null);
          setLoadError("Lookup options could not be loaded.");
          setLoadedKey(searchKey);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [canSearch, fieldType, organizationId, search, searchKey, targetEntityId]);

  async function loadMore() {
    if (!canSearch || !organizationId || !nextCursor) {
      return;
    }
    setLoadingMore(true);
    try {
      const result =
        fieldType === "user"
          ? await searchUserLookups(organizationId, search, nextCursor)
          : await searchRecordLookups(organizationId, targetEntityId ?? "", search, nextCursor);
      setItems((current) => {
        const seen = new Set(current.map((item) => item.id));
        return [...current, ...result.items.filter((item) => !seen.has(item.id))];
      });
      setNextCursor(result.nextCursor);
    } catch {
      setLoadError("Lookup options could not be loaded.");
      setLoadedKey(searchKey);
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <div className="flex flex-col gap-2 text-sm">
      <label className="font-medium" htmlFor={fieldId}>
        {label}
        {required ? " *" : ""}
      </label>
      <p id={`${fieldId}-selected`}>{displayLabel(selectedItem, selected)}</p>
      {canSearch ? (
        <>
          <input
            id={fieldId}
            className="rounded border border-zinc-300 px-3 py-2"
            value={search}
            disabled={disabled}
            placeholder="Search"
            aria-controls={listId}
            aria-invalid={Boolean(error)}
            onChange={(event) => setSearch(event.target.value)}
          />
          {loading ? <p role="status">Loading {label}…</p> : null}
          {visibleError ? (
            <p role="alert" className="text-red-700">
              {visibleError}
            </p>
          ) : null}
          <ul id={listId} className="flex flex-col gap-1" role="listbox" aria-label={label}>
            {items.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={item.id === selected}
                  className="w-full rounded border border-zinc-200 px-3 py-2 text-left"
                  disabled={disabled}
                  onClick={() => onChange?.(item.id)}
                >
                  {item.label ?? UNAVAILABLE_LOOKUP}
                </button>
              </li>
            ))}
          </ul>
          {items.length === 0 && !loading ? <p>No matching lookups.</p> : null}
          {nextCursor ? (
            <Button type="button" disabled={disabled || loading} onClick={() => void loadMore()}>
              Load more
            </Button>
          ) : null}
        </>
      ) : (
        <>
          <input
            id={fieldId}
            className="rounded border border-zinc-300 px-3 py-2"
            value={search}
            disabled
            placeholder="Search"
            aria-invalid={Boolean(error)}
            readOnly
          />
          <p role="status">{ISOLATED_LOOKUP}</p>
        </>
      )}
      {selected && !disabled ? (
        <Button type="button" onClick={() => onChange?.("")}>
          Clear {label}
        </Button>
      ) : null}
      {error ? (
        <span role="alert" className="text-red-700">
          {error}
        </span>
      ) : null}
    </div>
  );
}
