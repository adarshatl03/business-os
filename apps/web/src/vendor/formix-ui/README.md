# Vendored FormixUI source

BusinessOS copies the FormixUI control source it needs. It does not depend on the published `formix-ui` package, so a later package release cannot change these components.

- Upstream: https://github.com/adarshatl03/FormixUI
- Version copied: `0.0.8`
- Commit: see `SOURCE_COMMIT`
- License: MIT, copyright 2026 Adarsh. See `LICENSE`.

Copied files:

- `components/ui/TextInput.tsx`
- `components/ui/Textarea.tsx`
- `components/ui/Select.tsx`
- `components/ui/Checkbox.tsx`
- `components/ui/field/types.ts`
- `components/theme/ThemeContext.tsx`
- `components/theme/defaultTheme.ts`
- `components/theme/types.ts`

Local adaptations required to run inside Next.js with React Hook Form:

- Mark interactive modules as client components.
- Resolve `id` from `name` when the caller omits `id`.
- Keep native inputs uncontrolled when `value` is omitted, which is how `register()` works.
- Point `Select` at a local `SelectOption` type instead of the FormixUI schema module.
- Type `ComponentState.value` as `unknown` instead of `any`.
- Set `aria-invalid` when a field has an error.
- Expose field errors with `role="alert"`.

The controls still render native `input`, `select` and `textarea` elements and forward native props.
