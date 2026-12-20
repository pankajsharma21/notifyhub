from datetime import timedelta
from io import StringIO
from unittest.mock import MagicMock, patch

import requests
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from notifications.models import ChannelTemplate, NotificationLog, PushSubscription, Trigger
from notifications.providers import email as email_provider
from notifications.rendering import (
    build_email_html,
    extract_positional_indices,
    render_text,
    resolve_positional_values,
)
from notifications.services import check_inactive_users


def _mock_response(ok=True, status_code=200, payload=None):
    resp = MagicMock()
    resp.ok = ok
    resp.status_code = status_code
    resp.json.return_value = payload or {}
    resp.text = str(payload or "")
    return resp


class RenderingTests(TestCase):
    def test_extract_positional_indices_sorted_and_unique(self):
        self.assertEqual(extract_positional_indices("Hi {{2}}, code {{1}}, repeat {{2}}"), ["1", "2"])
        self.assertEqual(extract_positional_indices("No variables here"), [])

    def test_resolve_positional_values_uses_mappings_and_fallback(self):
        vals = resolve_positional_values(
            "Hello {{1}} ({{2}}) {{3}}",
            {"1": "user_name", "2": "order_id", "3": "days_inactive"},
            {"user_name": "Pankaj", "order_id": "ORD-1"},
        )
        self.assertEqual(vals, ["Pankaj", "ORD-1", "7"])

    def test_render_text_and_html_escape(self):
        self.assertEqual(
            render_text("Hi {{user_name}}, welcome to {{app_name}}", {"user_name": "Pankaj", "app_name": "NotifyHub"}),
            "Hi Pankaj, welcome to NotifyHub",
        )
        rendered_html = build_email_html("Hi {{user_name}}", {"user_name": "<script>alert(1)</script>"})
        self.assertNotIn("<script>", rendered_html)
        self.assertIn("&lt;script&gt;", rendered_html)


class NotificationSystemTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            email="admin@test.com",
            password="Password@123",
            full_name="Admin",
            phone="+919999999999",
        )
        self.user = User.objects.create_user(
            email="alice@test.com",
            password="Password@123",
            full_name="Alice",
            phone="+919876543210",
            last_seen_at=timezone.now(),
        )
        PushSubscription.objects.create(
            user=self.user,
            subscription_id="11111111-2222-3333-4444-555555555555",
            browser="Chrome",
        )
        self.login_trigger = Trigger.objects.create(
            key="login",
            name="Login",
            available_variables=["user_name", "login_time", "app_name"],
            is_system=True,
        )
        self.logout_trigger = Trigger.objects.create(
            key="logout",
            name="Logout",
            available_variables=["user_name", "logout_time", "app_name"],
            is_system=True,
        )
        self.wa_tpl = ChannelTemplate.objects.create(
            trigger=self.login_trigger,
            channel="whatsapp",
            provider_template_name="user_login_alert",
            body="Welcome back, {{1}}! Signed in at {{2}}.",
            variable_mappings={"1": "user_name", "2": "login_time"},
            approval_status="APPROVED",
            is_enabled=True,
        )
        self.email_tpl = ChannelTemplate.objects.create(
            trigger=self.login_trigger,
            channel="email",
            title="Login alert for {{user_name}}",
            body="Hi {{user_name}}, logged in at {{login_time}}.",
            approval_status="APPROVED",
            is_enabled=True,
        )
        self.push_tpl = ChannelTemplate.objects.create(
            trigger=self.login_trigger,
            channel="web_push",
            title="Welcome back",
            body="Hi {{user_name}}, welcome back!",
            web_enabled=True,
            ios_enabled=False,
            android_enabled=False,
            approval_status="LOCAL_ONLY",
            is_enabled=True,
        )

    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_admin_endpoints_enforce_rbac(self):
        self.assertEqual(self.client.get("/api/admin/triggers/").status_code, 401)
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.client.get("/api/admin/triggers/").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/logs/").status_code, 403)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get("/api/admin/triggers/").status_code, 200)

    def test_trigger_crud_and_system_protection(self):
        self.client.force_authenticate(user=self.admin)
        create_resp = self.client.post(
            "/api/admin/triggers/",
            {
                "key": "welcome-offer",
                "name": "Welcome Offer",
                "description": "Promo after signup",
                "available_variables": ["user_name", "coupon_code", "user_name"],
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, 201)
        self.assertEqual(create_resp.data["key"], "welcome_offer")
        self.assertEqual(create_resp.data["available_variables"], ["user_name", "coupon_code"])
        trigger_id = create_resp.data["id"]

        dup_resp = self.client.post(
            "/api/admin/triggers/",
            {"key": "welcome_offer", "name": "Duplicate"},
            format="json",
        )
        self.assertEqual(dup_resp.status_code, 400)

        patch_resp = self.client.patch(
            f"/api/admin/triggers/{trigger_id}/",
            {"name": "Welcome Offer Updated"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data["name"], "Welcome Offer Updated")

        sys_del = self.client.delete(f"/api/admin/triggers/{self.login_trigger.id}/")
        self.assertEqual(sys_del.status_code, 400)

        custom_del = self.client.delete(f"/api/admin/triggers/{trigger_id}/")
        self.assertEqual(custom_del.status_code, 204)

    def test_template_validation_rules(self):
        self.client.force_authenticate(user=self.admin)

        email_missing_subject = self.client.post(
            "/api/admin/templates/",
            {"trigger": self.logout_trigger.id, "channel": "email", "body": "Bye"},
            format="json",
        )
        self.assertEqual(email_missing_subject.status_code, 400)

        push_missing_title = self.client.post(
            "/api/admin/templates/",
            {"trigger": self.logout_trigger.id, "channel": "web_push", "body": "Bye"},
            format="json",
        )
        self.assertEqual(push_missing_title.status_code, 400)

        non_sequential_wa = self.client.post(
            "/api/admin/templates/",
            {
                "trigger": self.logout_trigger.id,
                "channel": "whatsapp",
                "provider_template_name": "Logout Notice!",
                "body": "Hi {{1}}, skipped placeholder {{3}}",
                "sync_to_provider": False,
            },
            format="json",
        )
        self.assertEqual(non_sequential_wa.status_code, 400)
        self.assertIn("body", non_sequential_wa.data)

        bad_url_push = self.client.post(
            "/api/admin/templates/",
            {
                "trigger": self.logout_trigger.id,
                "channel": "web_push",
                "title": "Bye",
                "body": "See you soon",
                "action_url": "javascript:alert(1)",
                "sync_to_provider": False,
            },
            format="json",
        )
        self.assertEqual(bad_url_push.status_code, 400)

    @override_settings(
        NOTIFICATION_DRY_RUN=False,
        WHATSAPP_ACCESS_TOKEN="wa-token",
        PHONE_NUMBER_ID="12345",
        EMAIL_PROVIDER="brevo",
        BREVO_API_KEY="brevo-key",
        BREVO_FROM_EMAIL="no-reply@example.com",
        ONESIGNAL_APP_ID="os-app",
        ONESIGNAL_REST_API_KEY="os-key",
    )
    @patch("requests.post")
    def test_login_fires_all_three_channels(self, mock_post):
        def fake_post(url, *args, **kwargs):
            if "graph.facebook.com" in url:
                return _mock_response(payload={"messages": [{"id": "wamid.1"}]})
            if "api.brevo.com" in url:
                return _mock_response(payload={"messageId": "<msg-1>"})
            if "api.onesignal.com" in url:
                return _mock_response(payload={"id": "os-notif-1"})
            return _mock_response(ok=False, status_code=404, payload={"error": url})

        mock_post.side_effect = fake_post

        resp = self.client.post(
            "/api/auth/login/",
            {"email": "alice@test.com", "password": "Password@123"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data["triggered_notifications"]), 3)

        calls_by_url = {call.args[0]: call.kwargs["json"] for call in mock_post.call_args_list}
        wa_payload = next(v for k, v in calls_by_url.items() if "graph.facebook.com" in k)
        self.assertEqual(wa_payload["to"], "919876543210")
        self.assertEqual(wa_payload["template"]["name"], "user_login_alert")
        self.assertEqual(wa_payload["template"]["components"][0]["parameters"][0]["text"], "Alice")

        email_payload = next(v for k, v in calls_by_url.items() if "api.brevo.com" in k)
        self.assertEqual(email_payload["to"][0]["email"], "alice@test.com")
        self.assertEqual(email_payload["subject"], "Login alert for Alice")

        push_payload = next(v for k, v in calls_by_url.items() if "api.onesignal.com" in k)
        self.assertEqual(push_payload["include_subscription_ids"], ["11111111-2222-3333-4444-555555555555"])
        self.assertEqual(push_payload["target_channel"], "push")

        statuses = set(NotificationLog.objects.values_list("status", flat=True))
        self.assertEqual(statuses, {"SENT"})

    @override_settings(
        NOTIFICATION_DRY_RUN=False,
        WHATSAPP_ACCESS_TOKEN="wa-token",
        PHONE_NUMBER_ID="12345",
        WHATSAPP_BUSINESS_ACCOUNT_ID="waba-99",
    )
    @patch("requests.get")
    @patch("requests.post")
    def test_whatsapp_template_create_sync_and_rejected_reason(self, mock_post, mock_get):
        mock_post.return_value = _mock_response(payload={"id": "meta-tpl-77", "status": "PENDING"})
        self.client.force_authenticate(user=self.admin)

        upsert_resp = self.client.post(
            "/api/admin/templates/",
            {
                "trigger": self.logout_trigger.id,
                "channel": "whatsapp",
                "provider_template_name": "Logout Notice Test",
                "body": "Bye {{1}} at {{2}}",
                "variable_mappings": {"1": "user_name", "2": "logout_time"},
                "sync_to_provider": True,
            },
            format="json",
        )
        self.assertEqual(upsert_resp.status_code, 201)
        tpl_id = upsert_resp.data["template"]["id"]
        self.assertEqual(upsert_resp.data["template"]["provider_template_name"], "logout_notice_test")
        self.assertEqual(upsert_resp.data["template"]["approval_status"], "PENDING")
        wa_body_component = mock_post.call_args.kwargs["json"]["components"][0]
        self.assertIn("example", wa_body_component)

        # Pending custom template is skipped until approved...
        skipped_test = self.client.post(
            f"/api/admin/templates/{tpl_id}/test/",
            {"recipient": "+919876543210"},
            format="json",
        )
        self.assertEqual(skipped_test.data["status"], "SKIPPED_NOT_APPROVED")

        # ...while hello_world sandbox smoke test still sends.
        mock_post.return_value = _mock_response(payload={"messages": [{"id": "wamid.hello"}]})
        hello_test = self.client.post(
            f"/api/admin/templates/{tpl_id}/test/",
            {"recipient": "+919876543210", "use_hello_world": True},
            format="json",
        )
        self.assertEqual(hello_test.data["status"], "SENT")
        self.assertEqual(mock_post.call_args.kwargs["json"]["template"]["name"], "hello_world")

        # Sync reflects Meta rejection reason.
        mock_get.return_value = _mock_response(
            payload={"id": "meta-tpl-77", "status": "REJECTED", "rejected_reason": "PROMOTIONAL"}
        )
        sync_resp = self.client.post(f"/api/admin/templates/{tpl_id}/sync/", format="json")
        self.assertEqual(sync_resp.data["template"]["approval_status"], "REJECTED")
        self.assertIn("PROMOTIONAL", sync_resp.data["template"]["provider_error"])

    @override_settings(
        NOTIFICATION_DRY_RUN=False,
        WHATSAPP_ACCESS_TOKEN="wa-token",
        PHONE_NUMBER_ID="12345",
        WHATSAPP_BUSINESS_ACCOUNT_ID="waba-99",
    )
    @patch("requests.get")
    @patch("requests.post")
    def test_whatsapp_upsert_falls_back_to_sync_when_template_exists(self, mock_post, mock_get):
        mock_post.return_value = _mock_response(
            ok=False,
            status_code=400,
            payload={"error": {"code": 2388024, "message": "Content already exists"}},
        )
        mock_get.return_value = _mock_response(
            payload={"data": [{"id": "meta-existing-1", "language": "en_US", "status": "APPROVED"}]}
        )
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post(
            "/api/admin/templates/",
            {
                "trigger": self.logout_trigger.id,
                "channel": "whatsapp",
                "provider_template_name": "existing_tpl",
                "body": "Hi {{1}}",
                "variable_mappings": {"1": "user_name"},
                "sync_to_provider": True,
            },
            format="json",
        )
        self.assertTrue(resp.data["sync_ok"])
        self.assertEqual(resp.data["template"]["approval_status"], "APPROVED")
        self.assertEqual(resp.data["template"]["provider_template_id"], "meta-existing-1")

    @override_settings(
        NOTIFICATION_DRY_RUN=False,
        EMAIL_PROVIDER="postmark",
        POSTMARKAPP_TOKEN="pm-token",
        POSTMARK_FROM_EMAIL="verified@example.com",
    )
    @patch("requests.post")
    def test_postmark_email_adapter(self, mock_post):
        mock_post.return_value = _mock_response(payload={"MessageID": "pm-123"})
        res = email_provider.send_email("to@example.com", "Hello", "Plain", "<p>Plain</p>")
        self.assertTrue(res.ok)
        self.assertEqual(res.message_id, "pm-123")
        self.assertEqual(mock_post.call_args.kwargs["headers"]["X-Postmark-Server-Token"], "pm-token")
        self.assertEqual(mock_post.call_args.kwargs["json"]["MessageStream"], "outbound")

    @override_settings(
        NOTIFICATION_DRY_RUN=False,
        EMAIL_PROVIDER="resend",
        RESEND_API_KEY="re-key",
        RESEND_FROM_EMAIL="verified@example.com",
    )
    @patch("requests.post")
    def test_resend_email_adapter_and_network_error(self, mock_post):
        mock_post.return_value = _mock_response(payload={"id": "re-456"})
        res = email_provider.send_email("to@example.com", "Hi", "Text", "<p>Text</p>")
        self.assertTrue(res.ok)
        self.assertEqual(res.message_id, "re-456")
        self.assertEqual(mock_post.call_args.kwargs["headers"]["Authorization"], "Bearer re-key")

        mock_post.side_effect = requests.ConnectionError("boom")
        failed = email_provider.send_email("to@example.com", "Hi", "Text", "<p>Text</p>")
        self.assertFalse(failed.ok)
        self.assertEqual(failed.status, "FAILED")
        self.assertIn("Resend request failed", failed.error)

    @override_settings(NOTIFICATION_DRY_RUN=False, WHATSAPP_ACCESS_TOKEN="", PHONE_NUMBER_ID="")
    def test_missing_provider_keys_log_failed_honestly(self):
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post(
            f"/api/admin/templates/{self.wa_tpl.id}/test/",
            {"recipient": "+919876543210"},
            format="json",
        )
        self.assertEqual(resp.data["status"], "FAILED")
        self.assertIn("WHATSAPP_ACCESS_TOKEN", resp.data["error_message"])

    @override_settings(NOTIFICATION_DRY_RUN=True)
    def test_disabled_channel_skipped_but_test_send_still_works(self):
        self.client.force_authenticate(user=self.admin)
        toggle_resp = self.client.patch(
            f"/api/admin/templates/{self.wa_tpl.id}/toggle/",
            {"is_enabled": False},
            format="json",
        )
        self.assertEqual(toggle_resp.status_code, 200)
        self.assertFalse(toggle_resp.data["is_enabled"])

        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "alice@test.com", "password": "Password@123"},
            format="json",
        )
        by_channel = {row["channel"]: row["status"] for row in login_resp.data["triggered_notifications"]}
        self.assertEqual(by_channel["whatsapp"], "SKIPPED_DISABLED")
        self.assertEqual(by_channel["email"], "SIMULATED")
        self.assertEqual(by_channel["web_push"], "SIMULATED")

        test_resp = self.client.post(
            f"/api/admin/templates/{self.wa_tpl.id}/test/",
            {"recipient": "+919876543210"},
            format="json",
        )
        self.assertEqual(test_resp.data["status"], "SIMULATED")
        self.assertTrue(test_resp.data["is_test"])

    @override_settings(NOTIFICATION_DRY_RUN=True)
    def test_missing_recipient_and_no_template_statuses(self):
        no_contact = User.objects.create_user(
            email="nocontact@test.com",
            password="Password@123",
            full_name="NoContact",
        )
        login_resp = self.client.post(
            "/api/auth/login/",
            {"email": "nocontact@test.com", "password": "Password@123"},
            format="json",
        )
        by_channel = {row["channel"]: row["status"] for row in login_resp.data["triggered_notifications"]}
        self.assertEqual(by_channel["whatsapp"], "SKIPPED_MISSING_RECIPIENT")
        self.assertEqual(by_channel["web_push"], "SKIPPED_MISSING_RECIPIENT")
        self.assertEqual(by_channel["email"], "SIMULATED")

        self.client.force_authenticate(user=no_contact)
        logout_resp = self.client.post("/api/auth/logout/", format="json")
        logout_statuses = {row["status"] for row in logout_resp.data["triggered_notifications"]}
        self.assertEqual(logout_statuses, {"SKIPPED_NO_TEMPLATE"})

    @override_settings(NOTIFICATION_DRY_RUN=True)
    def test_logs_filters_and_user_log_privacy(self):
        self.client.force_authenticate(user=self.admin)
        self.client.post(
            f"/api/admin/templates/{self.email_tpl.id}/test/",
            {"recipient": "test@example.com"},
            format="json",
        )
        self.client.post(
            "/api/auth/login/",
            {"email": "alice@test.com", "password": "Password@123"},
            format="json",
        )

        test_only = self.client.get("/api/admin/logs/?channel=email&is_test=true")
        self.assertEqual(len(test_only.data), 1)
        self.assertTrue(test_only.data[0]["is_test"])
        self.assertIn("provider_response", test_only.data[0])

        self.client.force_authenticate(user=self.user)
        user_logs = self.client.get("/api/my-notifications/")
        self.assertEqual(user_logs.status_code, 200)
        self.assertTrue(all(not row["is_test"] for row in user_logs.data))
        self.assertNotIn("provider_response", user_logs.data[0])

    @override_settings(NOTIFICATION_DRY_RUN=True)
    def test_inactivity_triggers_fire_once_per_cycle_and_via_api(self):
        Trigger.objects.create(key="inactive_1d", name="Inactive 1d")
        Trigger.objects.create(key="inactive_7d", name="Inactive 7d")
        User.objects.create_user(
            email="oneday@test.com",
            password="Password@123",
            full_name="OneDay",
            last_seen_at=timezone.now() - timedelta(days=2),
        )
        User.objects.create_user(
            email="week@test.com",
            password="Password@123",
            full_name="Week",
            last_seen_at=timezone.now() - timedelta(days=9),
        )

        self.client.force_authenticate(user=self.admin)
        first = self.client.post("/api/admin/triggers/run-inactivity/")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["inactive_1d"], 1)
        self.assertEqual(first.data["inactive_7d"], 1)

        second = check_inactive_users()
        self.assertEqual(second["inactive_1d"], 0)
        self.assertEqual(second["inactive_7d"], 0)

    def test_push_subscription_lifecycle(self):
        self.client.force_authenticate(user=self.user)
        create = self.client.post(
            "/api/push-subscriptions/",
            {"subscription_id": "sub-uuid-12345678", "browser": "Edge"},
            format="json",
        )
        self.assertEqual(create.status_code, 201)
        listing = self.client.get("/api/push-subscriptions/")
        self.assertEqual(len(listing.data), 2)

        delete = self.client.delete(
            "/api/push-subscriptions/",
            {"subscription_id": "sub-uuid-12345678"},
            format="json",
        )
        self.assertEqual(delete.data["deactivated"], 1)
        listing_after = self.client.get("/api/push-subscriptions/")
        self.assertEqual(len(listing_after.data), 1)

    @override_settings(
        NOTIFICATION_DRY_RUN=False,
        ONESIGNAL_APP_ID="os-app",
        ONESIGNAL_REST_API_KEY="os-key",
    )
    @patch("requests.post")
    def test_onesignal_template_enforces_web_only_flags(self, mock_post):
        mock_post.return_value = _mock_response(payload={"id": "tpl-os-123"})
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post(
            "/api/admin/templates/",
            {
                "trigger": self.logout_trigger.id,
                "channel": "web_push",
                "title": "Signed out",
                "body": "See you soon, {{user_name}}!",
                "web_enabled": True,
                "ios_enabled": False,
                "android_enabled": False,
                "sync_to_provider": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        sent = mock_post.call_args.kwargs["json"]
        self.assertTrue(sent["isAnyWeb"])
        self.assertFalse(sent["isIos"])
        self.assertFalse(sent["isAndroid"])

    def test_seed_defaults_command_is_idempotent(self):
        out1 = StringIO()
        call_command("seed_defaults", stdout=out1)
        count_triggers = Trigger.objects.count()
        count_templates = ChannelTemplate.objects.count()
        self.assertEqual(count_triggers, 6)
        self.assertEqual(count_templates, 18)

        out2 = StringIO()
        call_command("seed_defaults", stdout=out2)
        self.assertEqual(Trigger.objects.count(), count_triggers)
        self.assertEqual(ChannelTemplate.objects.count(), count_templates)
