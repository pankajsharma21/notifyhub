from django.contrib import admin

from .models import ChannelTemplate, NotificationLog, PushSubscription, Trigger


@admin.register(Trigger)
class TriggerAdmin(admin.ModelAdmin):
    list_display = ["key", "name", "is_active", "is_system", "created_at"]
    search_fields = ["key", "name"]


@admin.register(ChannelTemplate)
class ChannelTemplateAdmin(admin.ModelAdmin):
    list_display = [
        "trigger",
        "channel",
        "is_enabled",
        "approval_status",
        "provider_template_name",
        "last_synced_at",
    ]
    list_filter = ["channel", "is_enabled", "approval_status"]


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ["user", "subscription_id", "browser", "is_active", "updated_at"]
    search_fields = ["user__email", "subscription_id"]


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ["trigger_key", "channel", "status", "recipient", "is_test", "created_at"]
    list_filter = ["channel", "status", "is_test"]
    search_fields = ["trigger_key", "recipient", "error_message"]
