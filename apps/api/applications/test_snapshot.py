import json
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application, ApplicationVersion, NavigationItem
from applications.snapshot import (
    empty_manifest,
    manifest_checksum,
    validate_application_manifest,
)
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "application-manifest.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class ApplicationManifestFixtureTests(SimpleTestCase):
    def test_shared_fixture_matches_the_published_snapshot_contract(self) -> None:
        manifest = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        validated = validate_application_manifest(manifest)
        self.assertEqual(validated["formatVersion"], 1)
        self.assertTrue(manifest_checksum(validated).startswith("sha256:"))
        self.assertEqual(
            manifest_checksum(validated),
            manifest_checksum(json.loads(json.dumps(validated))),
        )

    def test_invalid_manifests_are_rejected(self) -> None:
        application_id = uuid4()
        version_id = uuid4()
        valid = empty_manifest(
            application_id=application_id,
            application_version_id=version_id,
        )
        validate_application_manifest(
            valid,
            application_id=application_id,
            application_version_id=version_id,
        )
        with self.assertRaises(ValidationError):
            validate_application_manifest({**valid, "formatVersion": 2})
        with self.assertRaises(ValidationError):
            validate_application_manifest({**valid, "extra": True})
        with self.assertRaises(ValidationError):
            validate_application_manifest({k: v for k, v in valid.items() if k != "navigation"})
        legacy = {k: v for k, v in valid.items() if k != "formSelections"}
        validate_application_manifest(
            legacy,
            application_id=application_id,
            application_version_id=version_id,
        )
        with self.assertRaises(ValidationError):
            validate_application_manifest(
                valid,
                application_id=uuid4(),
                application_version_id=version_id,
            )
        with self.assertRaises(ValidationError):
            validate_application_manifest(
                {
                    **valid,
                    "navigation": [
                        {"label": "One", "viewId": str(uuid4()), "order": 1},
                        {"label": "Two", "viewId": str(uuid4()), "order": 1},
                    ],
                }
            )
        validate_application_manifest(
            {
                **valid,
                "navigation": [
                    {"label": "Requests", "entityId": str(uuid4()), "order": 0},
                ],
            }
        )


class PublishedSnapshotIsolationTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("snapshot-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Snapshot Org",
            slug="snapshot-org",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        self.application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )

    def test_draft_navigation_does_not_mutate_published_manifest(self) -> None:
        version = ApplicationVersion(
            organization=self.organization,
            application=self.application,
            sequence=1,
            published_by=self.owner,
            published_at=timezone.now(),
        )
        version.manifest = empty_manifest(
            application_id=self.application.id,
            application_version_id=version.id,
        )
        version.checksum = manifest_checksum(version.manifest)
        version.full_clean()
        version.save()
        self.application.status = Application.Status.PUBLISHED
        self.application.active_version = version
        self.application.full_clean()
        self.application.save()

        NavigationItem.objects.create(
            organization=self.organization,
            application=self.application,
            label="Draft only",
            sort_order=0,
            target_view_id=uuid4(),
        )
        self.application.draft_revision = 2
        self.application.save()

        version.refresh_from_db()
        self.assertEqual(version.manifest["navigation"], [])
        self.assertEqual(self.application.active_version_id, version.id)
        mismatched = ApplicationVersion(
            organization=self.organization,
            application=self.application,
            sequence=2,
            manifest=empty_manifest(
                application_id=uuid4(),
                application_version_id=uuid4(),
            ),
            checksum="sha256:bad",
            published_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            mismatched.full_clean()
