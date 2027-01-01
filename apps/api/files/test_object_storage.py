import os
import subprocess
import sys

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings

from files.object_storage import (
    assert_anonymous_access_denied,
    ensure_private_bucket,
    require_object_storage_settings,
    s3_client,
)


class ObjectStorageConfigTests(SimpleTestCase):
    def test_local_and_ci_buckets_are_distinct(self) -> None:
        with override_settings(
            APP_ENV="local",
            OBJECT_STORAGE_ENDPOINT="http://127.0.0.1:8333",
            OBJECT_STORAGE_BUCKET="businessos-local",
            OBJECT_STORAGE_ACCESS_KEY="businessos",
            OBJECT_STORAGE_SECRET_KEY="businessos-local-storage",
        ):
            local = require_object_storage_settings()
        with override_settings(
            APP_ENV="ci",
            OBJECT_STORAGE_ENDPOINT="http://127.0.0.1:8333",
            OBJECT_STORAGE_BUCKET="businessos-ci",
            OBJECT_STORAGE_ACCESS_KEY="businessos",
            OBJECT_STORAGE_SECRET_KEY="businessos-local-storage",
        ):
            ci = require_object_storage_settings()
        self.assertEqual(local["bucket"], "businessos-local")
        self.assertEqual(ci["bucket"], "businessos-ci")
        self.assertNotEqual(local["bucket"], ci["bucket"])

    def test_production_rejects_local_emulator_settings(self) -> None:
        with override_settings(
            APP_ENV="production",
            OBJECT_STORAGE_ENDPOINT="http://127.0.0.1:8333",
            OBJECT_STORAGE_BUCKET="businessos-local",
            OBJECT_STORAGE_ACCESS_KEY="businessos",
            OBJECT_STORAGE_SECRET_KEY="businessos-local-storage",
        ):
            with self.assertRaises(ImproperlyConfigured):
                require_object_storage_settings()

    def test_deployed_settings_reject_local_emulator_configuration(self) -> None:
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "config.settings_production"
        env["IDENTITY_MFA_FERNET_KEY"] = os.environ.get("IDENTITY_MFA_FERNET_KEY", "")
        env["CSRF_TRUSTED_ORIGINS"] = "https://app.example.test"
        env["OBJECT_STORAGE_ENDPOINT"] = "http://127.0.0.1:8333"
        env["OBJECT_STORAGE_BUCKET"] = "businessos-local"
        env["OBJECT_STORAGE_ACCESS_KEY"] = "businessos"
        env["OBJECT_STORAGE_SECRET_KEY"] = "businessos-local-storage"
        rejected = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("dedicated object-storage bucket", rejected.stderr)

    def test_missing_bucket_is_rejected(self) -> None:
        with override_settings(
            APP_ENV="local",
            OBJECT_STORAGE_ENDPOINT="http://127.0.0.1:8333",
            OBJECT_STORAGE_BUCKET="",
            OBJECT_STORAGE_ACCESS_KEY="businessos",
            OBJECT_STORAGE_SECRET_KEY="businessos-local-storage",
        ):
            with self.assertRaises(ImproperlyConfigured):
                require_object_storage_settings()


class ObjectStorageIntegrationTests(TestCase):
    def test_private_bucket_rejects_anonymous_reads(self) -> None:
        bucket = ensure_private_bucket()
        self.assertEqual(bucket, "businessos-ci")
        client = s3_client()
        key = "health/anonymous-probe.txt"
        client.put_object(Bucket=bucket, Key=key, Body=b"secret-bytes", ContentType="text/plain")
        assert_anonymous_access_denied(key)
        stored = client.get_object(Bucket=bucket, Key=key)["Body"].read()
        self.assertEqual(stored, b"secret-bytes")
