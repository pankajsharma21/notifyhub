import os

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from notifications.models import ChannelTemplate, Trigger

DEFAULT_TRIGGERS = [
    {
        "key": "login",
        "name": "Login",
        "description": "Fires when a user signs in on the website.",
        "available_variables": ["user_name", "user_email", "login_time", "app_name"],
        "templates": {
            "whatsapp": {
                "provider_template_name": "user_login_alert",
                "category": "UTILITY",
                "title": "",
                "body": "Welcome back, {{1}}! You signed in at {{2}}.",
                "variable_mappings": {"1": "user_name", "2": "login_time"},
            },
            "email": {
                "title": "New sign-in to {{app_name}}",
                "body": "Hi {{user_name}},\n\nYou logged in successfully on {{login_time}}.\n\nIf this was not you, reset your password right away.",
                "variable_mappings": {},
            },
            "web_push": {
                "title": "Welcome back!",
                "body": "Hi {{user_name}}, you signed in at {{login_time}}.",
                "variable_mappings": {},
            },
        },
    },
    {
        "key": "logout",
        "name": "Logout",
        "description": "Fires when a user signs out of their session.",
        "available_variables": ["user_name", "user_email", "logout_time", "app_name"],
        "templates": {
            "whatsapp": {
                "provider_template_name": "user_logout_notice",
                "category": "UTILITY",
                "title": "",
                "body": "Hi {{1}}, you signed out at {{2}}. See you again soon.",
                "variable_mappings": {"1": "user_name", "2": "logout_time"},
            },
            "email": {
                "title": "You signed out of {{app_name}}",
                "body": "Hi {{user_name}},\n\nYour session ended at {{logout_time}}.\n\nSign back in anytime from the website.",
                "variable_mappings": {},
            },
            "web_push": {
                "title": "Signed out",
                "body": "You logged out at {{logout_time}}. See you soon!",
                "variable_mappings": {},
            },
        },
    },
    {
        "key": "inactive_1d",
        "name": "Not logged in for 1 day",
        "description": "Fires when a user has not visited for 24 hours.",
        "available_variables": ["user_name", "user_email", "days_inactive", "app_name"],
        "templates": {
            "whatsapp": {
                "provider_template_name": "inactive_one_day",
                "category": "MARKETING",
                "title": "",
                "body": "Hi {{1}}, we noticed you have been away for {{2}} day. Drop by to check what is new.",
                "variable_mappings": {"1": "user_name", "2": "days_inactive"},
            },
            "email": {
                "title": "We missed you today, {{user_name}}",
                "body": "Hi {{user_name}},\n\nIt has been {{days_inactive}} day since your last visit to {{app_name}}.\n\nCome back and pick up where you left off.",
                "variable_mappings": {},
            },
            "web_push": {
                "title": "Still around?",
                "body": "Hey {{user_name}}, come back and see what is new today.",
                "variable_mappings": {},
            },
        },
    },
    {
        "key": "inactive_7d",
        "name": "Not logged in for 1 week",
        "description": "Fires when a user has not visited for 7 days.",
        "available_variables": ["user_name", "user_email", "days_inactive", "app_name"],
        "templates": {
            "whatsapp": {
                "provider_template_name": "inactive_one_week",
                "category": "MARKETING",
                "title": "",
                "body": "We miss you, {{1}}! It has been {{2}} days since your last visit. Come back soon.",
                "variable_mappings": {"1": "user_name", "2": "days_inactive"},
            },
            "email": {
                "title": "It has been a week since your last visit",
                "body": "Hi {{user_name}},\n\nIt has been {{days_inactive}} days since you visited {{app_name}}.\n\nSign in to see your recent updates.",
                "variable_mappings": {},
            },
            "web_push": {
                "title": "Come visit us again",
                "body": "Hi {{user_name}}, it has been a week. Check out what is new!",
                "variable_mappings": {},
            },
        },
    },
    {
        "key": "password_reset",
        "name": "Password reset",
        "description": "Fires when a user asks to reset their password.",
        "available_variables": ["user_name", "user_email", "reset_url", "expiry_minutes", "app_name"],
        "templates": {
            "whatsapp": {
                "provider_template_name": "password_reset_request",
                "category": "UTILITY",
                "title": "",
                "body": "Hi {{1}}, a password reset was requested for your account. Your link expires in {{2}} minutes.",
                "variable_mappings": {"1": "user_name", "2": "expiry_minutes"},
            },
            "email": {
                "title": "Reset your {{app_name}} password",
                "body": "Hi {{user_name}},\n\nUse the link below to reset your password (expires in {{expiry_minutes}} minutes):\n{{reset_url}}\n\nIf you did not request this, you can safely ignore this email.",
                "variable_mappings": {},
            },
            "web_push": {
                "title": "Password reset requested",
                "body": "Check your email for the reset link. Valid for {{expiry_minutes}} minutes.",
                "variable_mappings": {},
            },
        },
    },
    {
        "key": "order_placed",
        "name": "Order placed",
        "description": "Fires when a user completes an order or booking.",
        "available_variables": ["user_name", "order_id", "item_name", "amount", "app_name"],
        "templates": {
            "whatsapp": {
                "provider_template_name": "order_confirmation",
                "category": "UTILITY",
                "title": "",
                "body": "Hi {{1}}, your order {{2}} for {{3}} is confirmed.",
                "variable_mappings": {"1": "user_name", "2": "order_id", "3": "amount"},
            },
            "email": {
                "title": "Order confirmed: {{order_id}}",
                "body": "Hi {{user_name}},\n\nThank you for your order.\nOrder ID: {{order_id}}\nItem: {{item_name}}\nAmount: {{amount}}",
                "variable_mappings": {},
            },
            "web_push": {
                "title": "Order confirmed!",
                "body": "{{item_name}} ({{order_id}}) for {{amount}} is confirmed.",
                "variable_mappings": {},
            },
        },
    },
]


class Command(BaseCommand):
    help = "Seed default admin/demo users, triggers, and channel templates idempotently."

    def handle(self, *args, **options):
        admin_email = os.getenv("ADMIN_EMAIL", "admin@example.com").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "ChangeMe@123")
        admin_name = os.getenv("ADMIN_NAME", "Admin User")

        if not User.objects.filter(email=admin_email).exists():
            User.objects.create_superuser(
                email=admin_email,
                password=admin_password,
                full_name=admin_name,
            )
            self.stdout.write(self.style.SUCCESS(f"Created admin user: {admin_email}"))
        else:
            self.stdout.write(f"Admin user already exists: {admin_email}")

        demo_email = "user@example.com"
        if not User.objects.filter(email=demo_email).exists():
            demo_user = User.objects.create_user(
                email=demo_email,
                password="DemoUser@123",
                full_name="Demo User",
                last_seen_at=timezone.now(),
            )
            self.stdout.write(self.style.SUCCESS(f"Created demo user: {demo_user.email}"))

        created_triggers = 0
        created_templates = 0
        for item in DEFAULT_TRIGGERS:
            trigger, t_created = Trigger.objects.get_or_create(
                key=item["key"],
                defaults={
                    "name": item["name"],
                    "description": item["description"],
                    "available_variables": item["available_variables"],
                    "is_system": True,
                    "is_active": True,
                },
            )
            if t_created:
                created_triggers += 1

            for channel, tpl_data in item["templates"].items():
                default_status = (
                    ChannelTemplate.APPROVAL_APPROVED
                    if channel == ChannelTemplate.CHANNEL_EMAIL
                    else (
                        ChannelTemplate.APPROVAL_LOCAL_ONLY
                        if channel == ChannelTemplate.CHANNEL_WEB_PUSH
                        else ChannelTemplate.APPROVAL_DRAFT
                    )
                )
                _, c_created = ChannelTemplate.objects.get_or_create(
                    trigger=trigger,
                    channel=channel,
                    defaults={
                        "is_enabled": True,
                        "provider_template_name": tpl_data.get("provider_template_name", ""),
                        "category": tpl_data.get("category", "UTILITY"),
                        "language": "en_US",
                        "title": tpl_data.get("title", ""),
                        "body": tpl_data["body"],
                        "variable_mappings": tpl_data.get("variable_mappings", {}),
                        "web_enabled": True,
                        "ios_enabled": False,
                        "android_enabled": False,
                        "approval_status": default_status,
                    },
                )
                if c_created:
                    created_templates += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete. Created {created_triggers} trigger(s) and {created_templates} template(s)."
            )
        )
