# Contributing to BusinessOS

This repository is in early engineering setup. Follow [AGENTS.md](AGENTS.md) and the story/task IDs in [TODO.md](TODO.md).

## Rules

- Use synthetic fixtures only. Do not copy employer code, customer records, secrets or production databases.
- Do not commit `.env`, credentials or generated local databases.
- Keep API, metadata and client types aligned with `docs/`.
- Organization isolation, default deny and server-side authorization are mandatory.
- Public FormixUI (`formix-ui@0.0.8`) is not a BusinessOS dependency. Use the internal adapter documented in `docs/FORMIXUI_AUDIT.md`.
- Do not deploy, run destructive resets against shared environments, or enable real customer data without the applicable gates.
- `infrastructure/scripts/reset-local.sh` deletes the local PostgreSQL volume. It requires `RESET_CONFIRM=yes`.

## Local checks

See [README.md](README.md) for verified commands. Record actual command output; do not mark TODO items complete without evidence.

## License

This repository is proprietary. See [LICENSE](LICENSE). FormixUI remains a separate MIT-licensed project.
