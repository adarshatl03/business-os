import os
import subprocess
import sys

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from identity.mfa_crypto import decrypt_mfa_secret, encrypt_mfa_secret


def _setup_settings(module: str, *, fernet_key: str | None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = module
    if fernet_key is None:
        env.pop("IDENTITY_MFA_FERNET_KEY", None)
    else:
        env["IDENTITY_MFA_FERNET_KEY"] = fernet_key
    return subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


class MfaSecretEncryptionTests(SimpleTestCase):
    def test_encrypt_round_trip_hides_the_totp_secret(self) -> None:
        secret = "JBSWY3DPEHPK3PXP"
        stored = encrypt_mfa_secret(secret)
        self.assertNotEqual(stored, secret)
        self.assertNotIn(secret, stored)
        self.assertEqual(decrypt_mfa_secret(stored), secret)

    def test_decrypt_rejects_plaintext_and_tampered_values(self) -> None:
        self.assertEqual(decrypt_mfa_secret("JBSWY3DPEHPK3PXP"), "")
        stored = encrypt_mfa_secret("JBSWY3DPEHPK3PXP")
        self.assertEqual(decrypt_mfa_secret(stored[:-2] + "aa"), "")

    @override_settings(IDENTITY_MFA_FERNET_KEY="")
    def test_missing_key_fails_closed(self) -> None:
        with self.assertRaises(ImproperlyConfigured):
            encrypt_mfa_secret("JBSWY3DPEHPK3PXP")

    def test_local_settings_reject_missing_and_placeholder_keys(self) -> None:
        missing = _setup_settings("config.settings_local", fernet_key=None)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("IDENTITY_MFA_FERNET_KEY must be set", missing.stderr)

        placeholder = _setup_settings(
            "config.settings_local",
            fernet_key="replace-with-a-generated-fernet-key",
        )
        self.assertNotEqual(placeholder.returncode, 0)
        self.assertIn("IDENTITY_MFA_FERNET_KEY is not a valid Fernet key.", placeholder.stderr)

        for module in ("config.settings_staging", "config.settings_production"):
            rejected = _setup_settings(module, fernet_key="replace-with-a-generated-fernet-key")
            self.assertNotEqual(rejected.returncode, 0, module)
            self.assertIn("IDENTITY_MFA_FERNET_KEY is not a valid Fernet key.", rejected.stderr)
