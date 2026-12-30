import type { ButtonHTMLAttributes } from "react";

export function Button({ className, children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={`rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 ${className ?? ""}`.trim()}
      {...props}
    >
      {children}
    </button>
  );
}
