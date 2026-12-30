from django.core.management import call_command
from django.db import connection
from django.test import TestCase

from bootstrap.models import EnvironmentSeed


class SeedSyntheticTests(TestCase):
    def test_seed_writes_synthetic_marker_on_postgresql(self) -> None:
        self.assertEqual(connection.vendor, "postgresql")
        call_command("seed_synthetic")
        marker = EnvironmentSeed.objects.get(key="local-dev")
        self.assertEqual(marker.payload["kind"], "synthetic")
        self.assertEqual(marker.payload["note"], "Local bootstrap only. No customer records.")
