#!/usr/bin/env bash
# Scan committed secrets and npm dependencies. Does not use production credentials.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "scan.sh requires a git checkout." >&2
  exit 1
fi

echo "== Reject committed local env files =="
if git ls-files --error-unmatch .env >/dev/null 2>&1; then
  echo ".env must not be committed" >&2
  exit 1
fi
if git ls-files | grep -E '(^|/)\.env(\.|$)' | grep -v '\.env\.example$' >/dev/null; then
  echo "Committed env files other than .env.example are not allowed" >&2
  git ls-files | grep -E '(^|/)\.env(\.|$)' | grep -v '\.env\.example$' >&2
  exit 1
fi

echo "== Scan tracked files for private keys =="
if git grep --untracked -I -n -E 'BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY' -- ':!.env.example' >/dev/null; then
  echo "Private key material found in tracked or untracked files" >&2
  git grep --untracked -I -n -E 'BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY' -- ':!.env.example' >&2
  exit 1
fi

echo "== npm audit =="
npm audit --prefix apps/web --audit-level=high
npm audit --prefix tests/e2e --audit-level=high

echo "Secret and dependency scans passed."
