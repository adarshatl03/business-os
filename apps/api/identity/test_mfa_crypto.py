from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from identity.mfa_crypto import decrypt_mfa_secret, encrypt_mfa_secret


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
