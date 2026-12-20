from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ChannelTemplate, NotificationLog, PushSubscription, Trigger
from .serializers import (
    ChannelTemplateSerializer,
    ChannelTemplateUpsertSerializer,
    NotificationLogSerializer,
    PushSubscriptionSerializer,
    TestSendSerializer,
    ToggleTemplateSerializer,
    TriggerSerializer,
    UserNotificationLogSerializer,
)
from .services import (
    check_inactive_users,
    get_provider_status,
    send_test_notification,
    sync_template_with_provider,
)


class AdminTriggerListCreateView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        triggers = Trigger.objects.prefetch_related("templates").all()
        return Response(
            {
                "triggers": TriggerSerializer(triggers, many=True).data,
                "providers": get_provider_status(),
            }
        )

    def post(self, request):
        serializer = TriggerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        default_vars = serializer.validated_data.get("available_variables") or [
            "user_name",
            "user_email",
            "app_name",
        ]
        trigger = serializer.save(available_variables=default_vars, is_system=False)
        return Response(TriggerSerializer(trigger).data, status=status.HTTP_201_CREATED)


class AdminTriggerDetailView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def patch(self, request, pk):
        trigger = get_object_or_404(Trigger, pk=pk)
        serializer = TriggerSerializer(trigger, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(TriggerSerializer(trigger).data)

    def delete(self, request, pk):
        trigger = get_object_or_404(Trigger, pk=pk)
        if trigger.is_system:
            return Response(
                {"detail": "Built-in triggers cannot be deleted. Disable them instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        trigger.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminTemplateUpsertView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        serializer = ChannelTemplateUpsertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        sync_to_provider = data.pop("sync_to_provider", True)

        trigger = data["trigger"]
        channel = data["channel"]
        existing = ChannelTemplate.objects.filter(trigger=trigger, channel=channel).first()
        name_changed = (
            existing
            and channel == ChannelTemplate.CHANNEL_WHATSAPP
            and existing.provider_template_name != data.get("provider_template_name")
        )

        defaults = {
            "is_enabled": data["is_enabled"],
            "provider_template_name": data.get("provider_template_name", ""),
            "category": data["category"],
            "language": data["language"],
            "title": data.get("title", ""),
            "body": data["body"],
            "footer": data.get("footer", ""),
            "action_url": data.get("action_url", ""),
            "web_enabled": data["web_enabled"],
            "ios_enabled": data["ios_enabled"],
            "android_enabled": data["android_enabled"],
            "variable_mappings": data.get("variable_mappings", {}),
        }
        if name_changed:
            defaults["provider_template_id"] = ""
            defaults["approval_status"] = ChannelTemplate.APPROVAL_DRAFT

        template, created = ChannelTemplate.objects.update_or_create(
            trigger=trigger,
            channel=channel,
            defaults=defaults,
        )

        sync_ok = True
        sync_error = ""
        if sync_to_provider:
            sync_ok, sync_error = sync_template_with_provider(template, push_changes=True)
            template.refresh_from_db()

        return Response(
            {
                "template": ChannelTemplateSerializer(template).data,
                "sync_ok": sync_ok,
                "sync_error": sync_error,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AdminTemplateToggleView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def patch(self, request, pk):
        template = get_object_or_404(ChannelTemplate, pk=pk)
        serializer = ToggleTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        template.is_enabled = serializer.validated_data["is_enabled"]
        template.save(update_fields=["is_enabled", "updated_at"])
        return Response(ChannelTemplateSerializer(template).data)


class AdminTemplateSyncView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        template = get_object_or_404(ChannelTemplate, pk=pk)
        push_changes = bool(request.data.get("push", False))
        sync_ok, sync_error = sync_template_with_provider(template, push_changes=push_changes)
        template.refresh_from_db()
        return Response(
            {
                "template": ChannelTemplateSerializer(template).data,
                "sync_ok": sync_ok,
                "sync_error": sync_error,
            }
        )


class AdminTemplateTestSendView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        template = get_object_or_404(ChannelTemplate.objects.select_related("trigger"), pk=pk)
        serializer = TestSendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log = send_test_notification(
            template=template,
            recipient=serializer.validated_data.get("recipient", ""),
            sample_variables=serializer.validated_data.get("sample_variables", {}),
            user=request.user,
            use_hello_world=serializer.validated_data.get("use_hello_world", False),
        )
        return Response(NotificationLogSerializer(log).data)


class AdminNotificationLogsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        qs = NotificationLog.objects.select_related("user").all()
        trigger_key = request.query_params.get("trigger")
        channel = request.query_params.get("channel")
        log_status = request.query_params.get("status")
        is_test = request.query_params.get("is_test")
        if trigger_key:
            qs = qs.filter(trigger_key=trigger_key)
        if channel:
            qs = qs.filter(channel=channel)
        if log_status:
            qs = qs.filter(status=log_status)
        if is_test in ("true", "1"):
            qs = qs.filter(is_test=True)
        elif is_test in ("false", "0"):
            qs = qs.filter(is_test=False)
        return Response(NotificationLogSerializer(qs[:100], many=True).data)


class AdminRunInactivityCheckView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        summary = check_inactive_users()
        return Response(summary)


class UserPushSubscriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        subs = PushSubscription.objects.filter(user=request.user, is_active=True)
        return Response(PushSubscriptionSerializer(subs, many=True).data)

    def post(self, request):
        serializer = PushSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sub_id = serializer.validated_data["subscription_id"]
        browser = serializer.validated_data.get("browser", "")
        subscription, created = PushSubscription.objects.update_or_create(
            subscription_id=sub_id,
            defaults={
                "user": request.user,
                "browser": browser,
                "is_active": True,
            },
        )
        return Response(
            PushSubscriptionSerializer(subscription).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def delete(self, request):
        sub_id = (request.data.get("subscription_id") or request.query_params.get("subscription_id") or "").strip()
        qs = PushSubscription.objects.filter(user=request.user, is_active=True)
        if sub_id:
            qs = qs.filter(subscription_id=sub_id)
        updated = qs.update(is_active=False)
        return Response({"deactivated": updated})


class UserNotificationLogsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = NotificationLog.objects.filter(user=request.user, is_test=False)[:30]
        return Response(UserNotificationLogSerializer(qs, many=True).data)
