from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase

from bootstrap.models import EnvironmentSeed


class SeedSyntheticTests(TestCase):
    def test_seed_requires_postgresql(self) -> None:
        if connection.vendor == "postgresql":
            call_command("seed_synthetic")
            marker = EnvironmentSeed.objects.get(key="local-dev")
            self.assertEqual(marker.payload["kind"], "synthetic")
            return
        with self.assertRaises(CommandError):
            call_command("seed_synthetic")
