import re

from django.conf import settings
from django.db import models


def slugify_template_name(value):
    cleaned = re.sub(r"[^a-z0-9_]+", "_", (value or "").strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned[:128]


class Trigger(models.Model):
    key = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    available_variables = models.JSONField(default=list, blank=True)
    is_system = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.name} ({self.key})"


class ChannelTemplate(models.Model):
    CHANNEL_WHATSAPP = "whatsapp"
    CHANNEL_EMAIL = "email"
    CHANNEL_WEB_PUSH = "web_push"

    CHANNEL_CHOICES = [
        (CHANNEL_WHATSAPP, "WhatsApp"),
        (CHANNEL_EMAIL, "Email"),
        (CHANNEL_WEB_PUSH, "Web Push"),
    ]

    CATEGORY_CHOICES = [
        ("UTILITY", "Utility"),
        ("MARKETING", "Marketing"),
        ("AUTHENTICATION", "Authentication"),
    ]

    APPROVAL_DRAFT = "DRAFT"
    APPROVAL_PENDING = "PENDING"
    APPROVAL_APPROVED = "APPROVED"
    APPROVAL_REJECTED = "REJECTED"
    APPROVAL_PAUSED = "PAUSED"
    APPROVAL_LOCAL_ONLY = "LOCAL_ONLY"

    APPROVAL_CHOICES = [
        (APPROVAL_DRAFT, "Draft"),
        (APPROVAL_PENDING, "Pending"),
        (APPROVAL_APPROVED, "Approved"),
        (APPROVAL_REJECTED, "Rejected"),
        (APPROVAL_PAUSED, "Paused"),
        (APPROVAL_LOCAL_ONLY, "Saved Locally"),
    ]

    trigger = models.ForeignKey(Trigger, on_delete=models.CASCADE, related_name="templates")
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    is_enabled = models.BooleanField(default=True)

    # External provider references (Meta template name/ID or OneSignal template ID)
    provider_template_name = models.CharField(max_length=128, blank=True)
    provider_template_id = models.CharField(max_length=128, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="UTILITY")
    language = models.CharField(max_length=12, default="en_US")

    # Content
    title = models.CharField(
        max_length=200,
        blank=True,
        help_text="Email subject, Web Push heading, or optional WhatsApp text header",
    )
    body = models.TextField()
    footer = models.CharField(max_length=160, blank=True)
    action_url = models.CharField(max_length=300, blank=True)

    # Web Push platform flags (Web Push only by assignment design)
    web_enabled = models.BooleanField(default=True)
    ios_enabled = models.BooleanField(default=False)
    android_enabled = models.BooleanField(default=False)

    # Maps WhatsApp positional indices ("1": "user_name") or named template defaults
    variable_mappings = models.JSONField(default=dict, blank=True)

    approval_status = models.CharField(max_length=20, choices=APPROVAL_CHOICES, default=APPROVAL_DRAFT)
    provider_error = models.TextField(blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("trigger", "channel")
        ordering = ["trigger_id", "channel"]

    def save(self, *args, **kwargs):
        if self.channel == self.CHANNEL_WHATSAPP:
            if not self.provider_template_name:
                self.provider_template_name = slugify_template_name(f"{self.trigger.key}_whatsapp")
            else:
                self.provider_template_name = slugify_template_name(self.provider_template_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.trigger.key} / {self.channel}"


class PushSubscription(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="push_subscriptions",
    )
    subscription_id = models.CharField(max_length=128, unique=True)
    browser = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.user.email} -> {self.subscription_id}"


class NotificationLog(models.Model):
    STATUS_SENT = "SENT"
    STATUS_SIMULATED = "SIMULATED"
    STATUS_FAILED = "FAILED"
    STATUS_SKIPPED_DISABLED = "SKIPPED_DISABLED"
    STATUS_SKIPPED_NO_TEMPLATE = "SKIPPED_NO_TEMPLATE"
    STATUS_SKIPPED_MISSING_RECIPIENT = "SKIPPED_MISSING_RECIPIENT"
    STATUS_SKIPPED_NOT_APPROVED = "SKIPPED_NOT_APPROVED"

    STATUS_CHOICES = [
        (STATUS_SENT, "Sent"),
        (STATUS_SIMULATED, "Simulated"),
        (STATUS_FAILED, "Failed"),
        (STATUS_SKIPPED_DISABLED, "Skipped (Disabled)"),
        (STATUS_SKIPPED_NO_TEMPLATE, "Skipped (No Template)"),
        (STATUS_SKIPPED_MISSING_RECIPIENT, "Skipped (No Recipient)"),
        (STATUS_SKIPPED_NOT_APPROVED, "Skipped (Not Approved)"),
    ]

    trigger = models.ForeignKey(Trigger, null=True, blank=True, on_delete=models.SET_NULL, related_name="logs")
    trigger_key = models.CharField(max_length=64, db_index=True)
    channel = models.CharField(max_length=20, choices=ChannelTemplate.CHANNEL_CHOICES, db_index=True)
    template = models.ForeignKey(ChannelTemplate, null=True, blank=True, on_delete=models.SET_NULL)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notification_logs",
    )
    recipient = models.CharField(max_length=200, blank=True)
    rendered_title = models.CharField(max_length=255, blank=True)
    rendered_body = models.TextField(blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, db_index=True)
    is_test = models.BooleanField(default=False)
    provider_message_id = models.CharField(max_length=160, blank=True)
    provider_response = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.trigger_key} [{self.channel}] {self.status}"
