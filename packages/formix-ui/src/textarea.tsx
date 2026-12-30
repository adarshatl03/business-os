import type { TextareaHTMLAttributes } from "react";

import { FieldFrame, controlClassName, describedBy } from "./field";
import type { FieldControlProps } from "./types";

export type TextareaProps = FieldControlProps &
  Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "id"> & {
    id?: string;
  };

export function Textarea({
  label,
  error,
  hint,
  required,
  id,
  className,
  ...props
}: TextareaProps) {
  const fieldId = id ?? props.name ?? "textarea";
  return (
    <FieldFrame id={fieldId} label={label} error={error} hint={hint} required={required}>
      <textarea
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy(fieldId, error, hint)}
        className={`${controlClassName} min-h-24 ${className ?? ""}`.trim()}
        {...props}
      />
    </FieldFrame>
  );
}
