# FormixUI compatibility and reuse record

**Date:** 2026-12-30  
**Trace:** E02-08, E04-04, ADR-009  
**Source inspected:** https://github.com/adarshatl03/FormixUI (`develop`, package version `0.0.8`, commit `8d521ad9d980bba699a1337d8d9de85a92c6d165`)

## License

FormixUI is a public repository created by the BusinessOS founder. The inspected `LICENSE` file is MIT, copyright 2026 Adarsh. Reuse or rewrite is authorized by the founder. BusinessOS itself remains proprietary. Copied FormixUI source keeps the MIT notice in `apps/web/src/vendor/formix-ui/LICENSE`.

## Findings

| Check | Result |
|---|---|
| Public source | Yes |
| License | MIT |
| Last push | 2026-01-17 |
| Open issues on GitHub | 66 at inspection time |
| Runtime | Vite demo/library, not Next.js App Router |
| Form stack | Formik and Yup as peer dependencies; Zod listed as `^3` |
| BusinessOS form stack | React Hook Form, Zod 4, Next.js 16, React 19 |
| Theme | Components require FormixUI theme context |
| Control implementation | Native `input`, `select` and `textarea` elements with forwarded HTML props |
| Fit for package dependency | Public FormixUI `0.0.8` is outdated relative to the pinned BusinessOS stack |

The founder authorized copying FormixUI source if needed, and later directed that BusinessOS must not consume FormixUI as a package. Copied source keeps the UI stable if the published package changes.

## Decision

Do not depend on `formix-ui` or an internal `@businessos/formix-ui` package.

Copy only the FormixUI source required for the current native controls into `apps/web/src/vendor/formix-ui`. Keep the native HTML tags and props. Apply the small local adaptations recorded in that folder so the controls run in Next.js with React Hook Form.

Do not copy the Vite playground, CLI, Formik renderer, schema form runtime, or unused field types until a screen needs them.

## Verification

- Web app imports vendored source through `apps/web/src/components/ui/form-controls.tsx`.
- `apps/web/package.json` has no FormixUI package dependency.
- Lint, typecheck, unit tests, production build, Playwright and a browser check of the preview form.

Founder confirmed this audit on 2026-12-31.
