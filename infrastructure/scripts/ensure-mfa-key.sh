# Ensure IDENTITY_MFA_FERNET_KEY is available for local/e2e Django processes.
# Local runs must set the key explicitly. CI may derive a throwaway key.

if [[ -n "${IDENTITY_MFA_FERNET_KEY:-}" ]]; then
  export IDENTITY_MFA_FERNET_KEY
  return 0 2>/dev/null || exit 0
fi

if [[ "${CI:-}" == "true" ]]; then
  if [[ -z "${DJANGO_SECRET_KEY:-}" ]]; then
    echo "Set DJANGO_SECRET_KEY before deriving the CI MFA key." >&2
    return 1 2>/dev/null || exit 1
  fi
  IDENTITY_MFA_FERNET_KEY="$(
    apps/api/.venv/bin/python - <<'PY'
import base64
import hashlib
import os

secret = os.environ["DJANGO_SECRET_KEY"]
print(
    base64.urlsafe_b64encode(
        hashlib.sha256(f"businessos-ci-mfa:{secret}".encode()).digest()
    ).decode()
)
PY
  )"
  export IDENTITY_MFA_FERNET_KEY
  return 0 2>/dev/null || exit 0
fi

echo "Set IDENTITY_MFA_FERNET_KEY before starting local or e2e API processes." >&2
return 1 2>/dev/null || exit 1
