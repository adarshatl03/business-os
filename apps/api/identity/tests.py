from concurrent.futures import ThreadPoolExecutor

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, connections, transaction
from django.test import TestCase, TransactionTestCase

from identity.email import normalize_email
from identity.models import User


class EmailNormalizationTests(TestCase):
    def test_normalize_strips_and_casefolds(self) -> None:
        self.assertEqual(
            normalize_email("  Ada.Lovelace@Example.COM  "), "ada.lovelace@example.com"
        )

    def test_normalize_rejects_invalid_email(self) -> None:
        with self.assertRaises(ValidationError):
            normalize_email("not-an-email")
        with self.assertRaises(ValidationError):
            normalize_email("   ")


class UserModelTests(TestCase):
    def test_auth_user_model_is_identity_user(self) -> None:
        self.assertEqual(connection.vendor, "postgresql")
        self.assertIs(get_user_model(), User)

    def test_create_user_stores_normalized_pending_account(self) -> None:
        user = User.objects.create_user("  Founder@Example.COM ", "synthetic-pass-1")
        user.refresh_from_db()
        self.assertEqual(user.email, "founder@example.com")
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertFalse(user.is_active)
        self.assertIsNone(user.email_verified_at)
        self.assertTrue(user.check_password("synthetic-pass-1"))
        self.assertNotEqual(user.password, "synthetic-pass-1")

    def test_duplicate_normalized_email_is_rejected(self) -> None:
        User.objects.create_user("owner@example.com", "synthetic-pass-1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user("OWNER@example.com", "synthetic-pass-2")

    def test_active_account_requires_verified_email(self) -> None:
        user = User(
            email="pending@example.com",
            state=User.State.ACTIVE,
        )
        user.set_password("synthetic-pass-1")
        with self.assertRaises(ValidationError):
            user.save()

    def test_deactivated_account_is_inactive(self) -> None:
        user = User.objects.create_user("former@example.com", "synthetic-pass-1")
        user.state = User.State.DEACTIVATED
        user.save()
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_invalid_state_is_rejected_by_database(self) -> None:
        user = User.objects.create_user("state@example.com", "synthetic-pass-1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(state="unknown")

    def test_unnormalized_email_is_rejected_by_database(self) -> None:
        user = User.objects.create_user("case@example.com", "synthetic-pass-1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(email="Case@example.com")


class ConcurrentEmailUniquenessTests(TransactionTestCase):
    def test_concurrent_duplicate_normalized_email_allows_one_insert(self) -> None:
        def _create() -> str:
            try:
                User.objects.create_user("race@example.com", "synthetic-pass-1")
                return "created"
            except IntegrityError:
                return "conflict"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: _create(), range(2)))

        self.assertEqual(sorted(results), ["conflict", "created"])
        self.assertEqual(User.objects.filter(email="race@example.com").count(), 1)
