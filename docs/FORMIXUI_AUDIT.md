# FormixUI compatibility and reuse record

**Date:** 2026-12-30  
**Trace:** E02-08, E04-04, ADR-009  
**Source inspected:** https://github.com/adarshatl03/FormixUI (`develop`, package version `0.0.8`)

## License

FormixUI is a public repository created by the BusinessOS founder. The inspected `LICENSE` file is MIT, copyright 2026 Adarsh. Reuse or rewrite is authorized by the founder. BusinessOS itself remains proprietary; FormixUI is not redistributed from this repository.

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
| Fit for E04 adapter | Public FormixUI `0.0.8` is outdated relative to the pinned BusinessOS stack |

The founder authorized copying FormixUI source if needed, and also authorized creating a new implementation that fixes issues in that library.

## Decision

Do not vendor or depend on the published `formix-ui@0.0.8` package.

Create an internal `@businessos/formix-ui` package with a small set of accessible form controls. The controls keep the FormixUI field contract (`label`, `error`, `required`, native input props) and work with React Hook Form. They do not copy the Vite playground, CLI, Formik renderer, or theme runtime.

The public FormixUI repository remains the long-term UI library. Later work can replace this internal package with a maintained FormixUI release after that library is rebuilt against the pinned stack.

## Verification

- Internal package is consumed by `apps/web` through an explicit adapter.
- Lint, typecheck and production build of the web app.
- Browser check of the adapter preview form.
