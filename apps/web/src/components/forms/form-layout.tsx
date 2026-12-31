"use client";

import type { ReactNode } from "react";

import { FieldControl, type RuntimeField } from "@/components/forms/field-registry";
import type { LookupAccess, LookupDisplay } from "@/components/forms/lookup-selector";
import type { FormLayoutNode } from "@/lib/form-definition";

export type FormLayoutLookupContext = {
  organizationId?: string;
  lookupAccess?: LookupAccess;
  lookups?: Record<string, LookupDisplay>;
};

export type FormLayoutFieldState = RuntimeField & {
  readOnly?: boolean;
};

function columnClass(count: number): string {
  if (count === 2) {
    return "grid grid-cols-1 gap-4 md:grid-cols-2";
  }
  if (count === 3) {
    return "grid grid-cols-1 gap-4 md:grid-cols-3";
  }
  if (count === 4) {
    return "grid grid-cols-1 gap-4 md:grid-cols-4";
  }
  return "grid grid-cols-1 gap-4";
}

function LayoutNode({
  node,
  fieldsById,
  inColumns,
  values,
  errors,
  disabled,
  readOnly,
  onChange,
  idPrefix,
  lookupContext,
}: {
  node: FormLayoutNode;
  fieldsById: Record<string, FormLayoutFieldState>;
  inColumns: boolean;
  values?: Record<string, unknown>;
  errors?: Record<string, string>;
  disabled?: boolean;
  readOnly?: boolean;
  onChange?: (fieldId: string, value: unknown) => void;
  idPrefix: string;
  lookupContext?: FormLayoutLookupContext;
}) {
  if (node.kind === "field") {
    const field = fieldsById[node.fieldId];
    const span = inColumns ? 1 : node.span;
    const interactive = Boolean(onChange);
    return (
      <div
        className="min-w-0"
        style={inColumns ? undefined : { gridColumn: `span ${Math.min(Math.max(span, 1), 12)}` }}
      >
        {field ? (
          <FieldControl
            field={field}
            controlId={`${idPrefix}-field-${node.id}`}
            value={values?.[field.id]}
            error={errors?.[field.id]}
            disabled={interactive ? Boolean(disabled) : true}
            readOnly={interactive ? Boolean(readOnly || field.readOnly) : true}
            organizationId={lookupContext?.organizationId}
            lookupAccess={lookupContext?.lookupAccess}
            lookupDisplay={lookupContext?.lookups?.[field.id]}
            onChange={interactive ? (value) => onChange?.(field.id, value) : undefined}
          />
        ) : (
          <p role="alert">This field is unavailable.</p>
        )}
      </div>
    );
  }
  if (node.kind === "columns") {
    return (
      <div className={columnClass(node.count ?? 1)} data-layout-kind="columns">
        {node.children.map((child) => (
          <LayoutNode
            key={child.id}
            node={child}
            fieldsById={fieldsById}
            inColumns
            values={values}
            errors={errors}
            disabled={disabled}
            readOnly={readOnly}
            onChange={onChange}
            idPrefix={idPrefix}
            lookupContext={lookupContext}
          />
        ))}
      </div>
    );
  }
  const headingId = `${idPrefix}-${node.id}`;
  return (
    <section
      aria-labelledby={headingId}
      className="flex flex-col gap-3 rounded border border-zinc-200 p-4"
      data-layout-kind={node.kind}
    >
      <h3 id={headingId} className="text-base font-medium">
        {node.label}
      </h3>
      <div className="grid grid-cols-12 gap-4">
        {node.children.map((child) => (
          <div
            key={child.id}
            className="min-w-0 col-span-12"
            style={
              child.kind === "field"
                ? { gridColumn: `span ${Math.min(Math.max(child.span, 1), 12)}` }
                : { gridColumn: "span 12" }
            }
          >
            <LayoutNode
              node={child}
              fieldsById={fieldsById}
              inColumns={false}
              values={values}
              errors={errors}
              disabled={disabled}
              readOnly={readOnly}
              onChange={onChange}
              idPrefix={idPrefix}
              lookupContext={lookupContext}
            />
          </div>
        ))}
      </div>
    </section>
  );
}

export function FormLayout({
  nodes,
  fieldsById,
  values,
  errors,
  disabled,
  readOnly,
  onChange,
  idPrefix = "layout",
  lookupContext,
}: {
  nodes: FormLayoutNode[];
  fieldsById: Record<string, FormLayoutFieldState>;
  values?: Record<string, unknown>;
  errors?: Record<string, string>;
  disabled?: boolean;
  readOnly?: boolean;
  onChange?: (fieldId: string, value: unknown) => void;
  idPrefix?: string;
  lookupContext?: FormLayoutLookupContext;
}): ReactNode {
  if (nodes.length === 0) {
    return <p>No layout nodes yet.</p>;
  }
  return (
    <div className="grid grid-cols-12 gap-4">
      {nodes.map((node) => (
        <div
          key={node.id}
          className="min-w-0 col-span-12"
          style={
            node.kind === "field"
              ? { gridColumn: `span ${Math.min(Math.max(node.span, 1), 12)}` }
              : { gridColumn: "span 12" }
          }
        >
          <LayoutNode
            node={node}
            fieldsById={fieldsById}
            inColumns={false}
            values={values}
            errors={errors}
            disabled={disabled}
            readOnly={readOnly}
            onChange={onChange}
            idPrefix={idPrefix}
            lookupContext={lookupContext}
          />
        </div>
      ))}
    </div>
  );
}
