import type { InputHTMLAttributes } from "react";

import { describedBy } from "./field";
import type { FieldControlProps } from "./types";

export type CheckboxProps = FieldControlProps &
  Omit<InputHTMLAttributes<HTMLInputElement>, "id" | "type"> & {
    id?: string;
  };

export function Checkbox({
  label,
  error,
  hint,
  required,
  id,
  className,
  ...props
}: CheckboxProps) {
  const fieldId = id ?? props.name ?? "checkbox";
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={fieldId} className="flex items-center gap-2 text-sm font-medium text-zinc-800">
        <input
          id={fieldId}
          type="checkbox"
          required={required}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy(fieldId, error, hint)}
          className={`h-4 w-4 rounded border-zinc-300 ${className ?? ""}`.trim()}
          {...props}
        />
        <span>
          {label}
          {required ? <span className="text-red-700"> *</span> : null}
        </span>
      </label>
      {hint ? (
        <p id={`${fieldId}-hint`} className="text-sm text-zinc-600">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={`${fieldId}-error`} className="text-sm text-red-700" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
