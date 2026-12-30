import type { InputHTMLAttributes } from "react";

import { FieldFrame, controlClassName, describedBy } from "./field";
import type { FieldControlProps } from "./types";

export type TextInputProps = FieldControlProps &
  Omit<InputHTMLAttributes<HTMLInputElement>, "id"> & {
    id?: string;
  };

export function TextInput({
  label,
  error,
  hint,
  required,
  id,
  className,
  ...props
}: TextInputProps) {
  const fieldId = id ?? props.name ?? "text-input";
  return (
    <FieldFrame id={fieldId} label={label} error={error} hint={hint} required={required}>
      <input
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy(fieldId, error, hint)}
        className={`${controlClassName} ${className ?? ""}`.trim()}
        {...props}
      />
    </FieldFrame>
  );
}
