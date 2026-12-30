import type { SelectHTMLAttributes } from "react";

import { FieldFrame, controlClassName, describedBy } from "./field";
import type { FieldControlProps } from "./types";

export type SelectOption = {
  value: string;
  label: string;
};

export type SelectProps = FieldControlProps &
  Omit<SelectHTMLAttributes<HTMLSelectElement>, "id"> & {
    id?: string;
    options: SelectOption[];
    placeholder?: string;
  };

export function Select({
  label,
  error,
  hint,
  required,
  id,
  className,
  options,
  placeholder,
  ...props
}: SelectProps) {
  const fieldId = id ?? props.name ?? "select";
  return (
    <FieldFrame id={fieldId} label={label} error={error} hint={hint} required={required}>
      <select
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy(fieldId, error, hint)}
        className={`${controlClassName} ${className ?? ""}`.trim()}
        {...props}
      >
        {placeholder ? <option value="">{placeholder}</option> : null}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </FieldFrame>
  );
}
