from datetime import timedelta
import hashlib
import re

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Order, PasswordResetToken, User
from notifications.models import ChannelTemplate, NotificationLog, Trigger


@override_settings(NOTIFICATION_DRY_RUN=True)
class AccountsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="pankaj@test.com",
            password="Password@123",
            full_name="Pankaj",
            phone="+91 98765-43210",
            last_seen_at=timezone.now() - timedelta(days=3),
            last_inactive_1d_notified_at=timezone.now() - timedelta(days=1),
            last_inactive_7d_notified_at=timezone.now() - timedelta(days=1),
        )
        self.other_user = User.objects.create_user(
            email="other@test.com",
            password="Password@123",
            full_name="Other",
        )
        for key, name in [
            ("login", "Login"),
            ("logout", "Logout"),
            ("password_reset", "Password reset"),
            ("order_placed", "Order placed"),
        ]:
            trigger = Trigger.objects.create(key=key, name=name, is_system=True)
            ChannelTemplate.objects.create(
                trigger=trigger,
                channel="email",
                title=f"{name} notice",
                body="Hi {{user_name}} {{reset_url}} {{order_id}} {{amount}}",
                approval_status="APPROVED",
            )

    def test_register_normalizes_email_and_phone(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "email": "  NewUser@Example.COM ",
                "full_name": "New User",
                "phone": "+91 (987) 654-3211",
                "password": "StrongPassword1",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["user"]["email"], "newuser@example.com")
        self.assertEqual(resp.data["user"]["phone"], "+919876543211")
        self.assertIn("access", resp.data["tokens"])
        self.assertIn("refresh", resp.data["tokens"])

    def test_register_rejects_duplicate_email(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "email": "PANKAJ@test.com",
                "full_name": "Duplicate",
                "password": "Password@123",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("email", resp.data)

    def test_login_invalid_credentials_rejected(self):
        resp = self.client.post(
            "/api/auth/login/",
            {"email": "pankaj@test.com", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_login_resets_inactivity_markers(self):
        resp = self.client.post(
            "/api/auth/login/",
            {"email": "pankaj@test.com", "password": "Password@123"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.last_login)
        self.assertIsNone(self.user.last_inactive_1d_notified_at)
        self.assertIsNone(self.user.last_inactive_7d_notified_at)

    def test_me_get_and_patch_profile(self):
        self.client.force_authenticate(user=self.user)
        get_resp = self.client.get("/api/auth/me/")
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.data["phone"], "+919876543210")

        patch_resp = self.client.patch(
            "/api/auth/me/",
            {"full_name": "Pankaj Sharma", "phone": "91 90000 11111"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data["full_name"], "Pankaj Sharma")
        self.assertEqual(patch_resp.data["phone"], "+919000011111")

    def test_refresh_and_logout_blacklists_refresh_token(self):
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "pankaj@test.com", "password": "Password@123"},
            format="json",
        )
        access = login_resp.data["tokens"]["access"]
        refresh = login_resp.data["tokens"]["refresh"]

        refresh_resp = self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(refresh_resp.status_code, 200)
        self.assertIn("access", refresh_resp.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_resp = self.client.post("/api/auth/logout/", {"refresh": refresh}, format="json")
        self.assertEqual(logout_resp.status_code, 200)
        self.assertTrue(
            NotificationLog.objects.filter(user=self.user, trigger_key="logout", channel="email").exists()
        )

        reused_resp = self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(reused_resp.status_code, 401)

    def test_password_reset_unknown_email_does_not_leak(self):
        resp = self.client.post(
            "/api/auth/password-reset/",
            {"email": "nobody@test.com"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(PasswordResetToken.objects.count(), 0)
        self.assertEqual(NotificationLog.objects.filter(trigger_key="password_reset").count(), 0)

    def test_password_reset_confirm_and_single_use_and_expiry(self):
        req_resp = self.client.post(
            "/api/auth/password-reset/",
            {"email": "pankaj@test.com"},
            format="json",
        )
        self.assertEqual(req_resp.status_code, 200)
        log = NotificationLog.objects.get(user=self.user, trigger_key="password_reset", channel="email")
        match = re.search(r"token=([A-Za-z0-9_-]+)", log.rendered_body)
        self.assertIsNotNone(match)
        raw_token = match.group(1)

        # Token is stored hashed, never raw.
        record = PasswordResetToken.objects.get(user=self.user)
        self.assertNotEqual(record.token_hash, raw_token)
        self.assertEqual(record.token_hash, hashlib.sha256(raw_token.encode("utf-8")).hexdigest())

        confirm_resp = self.client.post(
            "/api/auth/password-reset/confirm/",
            {"token": raw_token, "new_password": "NewPassword@456"},
            format="json",
        )
        self.assertEqual(confirm_resp.status_code, 200)

        # Second use must fail.
        reuse_resp = self.client.post(
            "/api/auth/password-reset/confirm/",
            {"token": raw_token, "new_password": "AnotherPassword@789"},
            format="json",
        )
        self.assertEqual(reuse_resp.status_code, 400)

        # Expired token must fail.
        expired_raw = "expired-token-sample"
        PasswordResetToken.objects.create(
            user=self.user,
            token_hash=hashlib.sha256(expired_raw.encode("utf-8")).hexdigest(),
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        expired_resp = self.client.post(
            "/api/auth/password-reset/confirm/",
            {"token": expired_raw, "new_password": "NewPassword@999"},
            format="json",
        )
        self.assertEqual(expired_resp.status_code, 400)

        # New password works.
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "pankaj@test.com", "password": "NewPassword@456"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, 200)

    def test_order_validation_isolation_and_trigger(self):
        self.client.force_authenticate(user=self.user)
        bad_resp = self.client.post(
            "/api/orders/",
            {"item_name": "Invalid Order", "amount": "0"},
            format="json",
        )
        self.assertEqual(bad_resp.status_code, 400)

        ok_resp = self.client.post(
            "/api/orders/",
            {"item_name": "Acoustic Band Booking", "amount": "15000.00"},
            format="json",
        )
        self.assertEqual(ok_resp.status_code, 201)
        order_number = ok_resp.data["order"]["order_number"]
        self.assertTrue(order_number.startswith("ORD-"))
        self.assertTrue(
            NotificationLog.objects.filter(
                user=self.user, trigger_key="order_placed", channel="email"
            ).exists()
        )

        Order.objects.create(user=self.other_user, item_name="Private Order", amount="500.00")
        list_resp = self.client.get("/api/orders/")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.data), 1)
        self.assertEqual(list_resp.data[0]["order_number"], order_number)
