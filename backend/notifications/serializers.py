import re

from rest_framework import serializers

from .models import ChannelTemplate, NotificationLog, PushSubscription, Trigger, slugify_template_name
from .rendering import extract_positional_indices


class ChannelTemplateSerializer(serializers.ModelSerializer):
    trigger_key = serializers.CharField(source="trigger.key", read_only=True)
    trigger_name = serializers.CharField(source="trigger.name", read_only=True)

    class Meta:
        model = ChannelTemplate
        fields = [
            "id",
            "trigger",
            "trigger_key",
            "trigger_name",
            "channel",
            "is_enabled",
            "provider_template_name",
            "provider_template_id",
            "category",
            "language",
            "title",
            "body",
            "footer",
            "action_url",
            "web_enabled",
            "ios_enabled",
            "android_enabled",
            "variable_mappings",
            "approval_status",
            "provider_error",
            "last_synced_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "provider_template_id",
            "approval_status",
            "provider_error",
            "last_synced_at",
            "created_at",
            "updated_at",
        ]


class ChannelTemplateUpsertSerializer(serializers.Serializer):
    trigger = serializers.PrimaryKeyRelatedField(queryset=Trigger.objects.all())
    channel = serializers.ChoiceField(choices=ChannelTemplate.CHANNEL_CHOICES)
    is_enabled = serializers.BooleanField(default=True)
    provider_template_name = serializers.CharField(max_length=128, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=ChannelTemplate.CATEGORY_CHOICES, default="UTILITY")
    language = serializers.CharField(max_length=12, default="en_US")
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    body = serializers.CharField(allow_blank=False)
    footer = serializers.CharField(max_length=160, required=False, allow_blank=True)
    action_url = serializers.CharField(max_length=300, required=False, allow_blank=True)
    web_enabled = serializers.BooleanField(default=True)
    ios_enabled = serializers.BooleanField(default=False)
    android_enabled = serializers.BooleanField(default=False)
    variable_mappings = serializers.DictField(
        child=serializers.CharField(allow_blank=True),
        required=False,
        default=dict,
    )
    sync_to_provider = serializers.BooleanField(default=True)

    def validate(self, attrs):
        channel = attrs["channel"]
        if channel == ChannelTemplate.CHANNEL_EMAIL and not (attrs.get("title") or "").strip():
            raise serializers.ValidationError({"title": "Email subject is required."})
        if channel == ChannelTemplate.CHANNEL_WEB_PUSH and not (attrs.get("title") or "").strip():
            raise serializers.ValidationError({"title": "Web Push title is required."})
        if channel == ChannelTemplate.CHANNEL_WHATSAPP:
            raw_name = attrs.get("provider_template_name") or f"{attrs['trigger'].key}_whatsapp"
            cleaned_name = slugify_template_name(raw_name)
            if not cleaned_name:
                raise serializers.ValidationError(
                    {"provider_template_name": "Template name must contain letters, numbers, or underscores."}
                )
            attrs["provider_template_name"] = cleaned_name
            for field_name in ("title", "body"):
                indices = [int(i) for i in extract_positional_indices(attrs.get(field_name, ""))]
                if indices and indices != list(range(1, len(indices) + 1)):
                    raise serializers.ValidationError(
                        {
                            field_name: (
                                "WhatsApp placeholders must be sequential starting from {{1}} "
                                "(e.g. {{1}}, {{2}})."
                            )
                        }
                    )
        action_url = (attrs.get("action_url") or "").strip()
        if action_url and not (action_url.startswith("http://") or action_url.startswith("https://")):
            raise serializers.ValidationError({"action_url": "Action URL must start with http:// or https://."})
        return attrs


class TriggerSerializer(serializers.ModelSerializer):
    channels = serializers.SerializerMethodField()

    class Meta:
        model = Trigger
        fields = [
            "id",
            "key",
            "name",
            "description",
            "available_variables",
            "is_system",
            "is_active",
            "channels",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "is_system", "created_at", "updated_at"]

    def validate_key(self, value):
        cleaned = re.sub(r"[^a-z0-9_]+", "_", value.strip().lower()).strip("_")
        if not cleaned:
            raise serializers.ValidationError("Trigger key must contain letters, numbers, or underscores.")
        return cleaned

    def validate_available_variables(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Must be a list of variable names.")
        cleaned = []
        for item in value:
            var = re.sub(r"[^a-zA-Z0-9_]", "", str(item).strip())
            if var and var not in cleaned:
                cleaned.append(var)
        return cleaned

    def get_channels(self, obj):
        templates = {t.channel: ChannelTemplateSerializer(t).data for t in obj.templates.all()}
        return {
            "whatsapp": templates.get("whatsapp"),
            "email": templates.get("email"),
            "web_push": templates.get("web_push"),
        }


class ToggleTemplateSerializer(serializers.Serializer):
    is_enabled = serializers.BooleanField()


class TestSendSerializer(serializers.Serializer):
    recipient = serializers.CharField(max_length=300, required=False, allow_blank=True)
    sample_variables = serializers.DictField(
        child=serializers.CharField(allow_blank=True),
        required=False,
        default=dict,
    )
    use_hello_world = serializers.BooleanField(default=False)


class PushSubscriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushSubscription
        fields = ["id", "subscription_id", "browser", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "is_active", "created_at", "updated_at"]

    def validate_subscription_id(self, value):
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise serializers.ValidationError("Invalid OneSignal subscription ID.")
        return cleaned


class NotificationLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True, default="")

    class Meta:
        model = NotificationLog
        fields = [
            "id",
            "trigger_key",
            "channel",
            "user",
            "user_email",
            "recipient",
            "rendered_title",
            "rendered_body",
            "status",
            "is_test",
            "provider_message_id",
            "provider_response",
            "error_message",
            "created_at",
        ]


class UserNotificationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationLog
        fields = [
            "id",
            "trigger_key",
            "channel",
            "recipient",
            "rendered_title",
            "rendered_body",
            "status",
            "is_test",
            "error_message",
            "created_at",
        ]
