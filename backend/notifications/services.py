from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from accounts.models import User

from .models import ChannelTemplate, NotificationLog, Trigger
from .providers import email as email_provider
from .providers import webpush as webpush_provider
from .providers import whatsapp as whatsapp_provider
from .rendering import (
    SAMPLE_VALUES,
    build_email_html,
    render_text,
    resolve_positional_values,
)

ALL_CHANNELS = [
    ChannelTemplate.CHANNEL_WHATSAPP,
    ChannelTemplate.CHANNEL_EMAIL,
    ChannelTemplate.CHANNEL_WEB_PUSH,
]


def _build_base_context(user=None, extra=None):
    ctx = {
        "app_name": settings.APP_NAME,
    }
    if user:
        ctx.update(
            {
                "user_name": user.full_name or user.email.split("@")[0],
                "user_email": user.email,
                "phone": user.phone or "",
            }
        )
    if extra:
        ctx.update(extra)
    return ctx


def _serialize_log_summary(log):
    return {
        "id": log.id,
        "trigger_key": log.trigger_key,
        "channel": log.channel,
        "status": log.status,
        "recipient": log.recipient,
        "provider_message_id": log.provider_message_id,
        "error_message": log.error_message,
        "is_test": log.is_test,
        "created_at": log.created_at.isoformat(),
    }


def _dispatch_single(
    trigger,
    trigger_key,
    channel,
    template,
    context,
    user=None,
    recipient_override="",
    is_test=False,
    use_hello_world=False,
):
    if not template:
        return NotificationLog.objects.create(
            trigger=trigger,
            trigger_key=trigger_key,
            channel=channel,
            user=user,
            status=NotificationLog.STATUS_SKIPPED_NO_TEMPLATE,
            is_test=is_test,
            error_message=f"No {channel} template configured for '{trigger_key}'.",
        )

    if not is_test and not template.is_enabled:
        return NotificationLog.objects.create(
            trigger=trigger,
            trigger_key=trigger_key,
            channel=channel,
            template=template,
            user=user,
            status=NotificationLog.STATUS_SKIPPED_DISABLED,
            is_test=is_test,
            error_message=f"{channel} channel is turned off for '{trigger_key}'.",
        )

    if channel == ChannelTemplate.CHANNEL_WHATSAPP:
        recipient = (recipient_override or (user.phone if user else "")).strip()
        if not recipient:
            return NotificationLog.objects.create(
                trigger=trigger,
                trigger_key=trigger_key,
                channel=channel,
                template=template,
                user=user,
                status=NotificationLog.STATUS_SKIPPED_MISSING_RECIPIENT,
                is_test=is_test,
                error_message="User does not have a WhatsApp phone number saved.",
            )

        if use_hello_world:
            result = whatsapp_provider.send_template_message(
                recipient_phone=recipient,
                template_name="hello_world",
                language_code="en_US",
            )
            return NotificationLog.objects.create(
                trigger=trigger,
                trigger_key=trigger_key,
                channel=channel,
                template=template,
                user=user,
                recipient=recipient,
                rendered_title="hello_world",
                rendered_body="Meta WhatsApp sandbox hello_world template",
                status=result.status,
                is_test=is_test,
                provider_message_id=result.message_id,
                provider_response=result.response,
                error_message=result.error,
            )

        if (
            not settings.NOTIFICATION_DRY_RUN
            and template.provider_template_id
            and template.approval_status in (ChannelTemplate.APPROVAL_PENDING, ChannelTemplate.APPROVAL_REJECTED)
        ):
            return NotificationLog.objects.create(
                trigger=trigger,
                trigger_key=trigger_key,
                channel=channel,
                template=template,
                user=user,
                recipient=recipient,
                rendered_title=template.provider_template_name,
                rendered_body=render_text(template.body, context, template.variable_mappings),
                status=NotificationLog.STATUS_SKIPPED_NOT_APPROVED,
                is_test=is_test,
                error_message=(
                    f"Template '{template.provider_template_name}' is {template.approval_status} on Meta. "
                    "Sync until APPROVED or use hello_world for sandbox smoke test."
                ),
            )

        header_params = resolve_positional_values(template.title, template.variable_mappings, context)
        body_params = resolve_positional_values(template.body, template.variable_mappings, context)
        rendered_title = render_text(template.title, context, template.variable_mappings)
        rendered_body = render_text(template.body, context, template.variable_mappings)

        result = whatsapp_provider.send_template_message(
            recipient_phone=recipient,
            template_name=template.provider_template_name,
            language_code=template.language or "en_US",
            body_params=body_params,
            header_params=header_params,
        )
        return NotificationLog.objects.create(
            trigger=trigger,
            trigger_key=trigger_key,
            channel=channel,
            template=template,
            user=user,
            recipient=recipient,
            rendered_title=rendered_title,
            rendered_body=rendered_body,
            status=result.status,
            is_test=is_test,
            provider_message_id=result.message_id,
            provider_response=result.response,
            error_message=result.error,
        )

    if channel == ChannelTemplate.CHANNEL_EMAIL:
        recipient = (recipient_override or (user.email if user else "")).strip()
        if not recipient:
            return NotificationLog.objects.create(
                trigger=trigger,
                trigger_key=trigger_key,
                channel=channel,
                template=template,
                user=user,
                status=NotificationLog.STATUS_SKIPPED_MISSING_RECIPIENT,
                is_test=is_test,
                error_message="User does not have an email address.",
            )

        subject = render_text(template.title or trigger_key, context, template.variable_mappings)
        text_body = render_text(template.body, context, template.variable_mappings)
        html_body = build_email_html(template.body, context, template.variable_mappings)
        result = email_provider.send_email(recipient, subject, text_body, html_body)
        return NotificationLog.objects.create(
            trigger=trigger,
            trigger_key=trigger_key,
            channel=channel,
            template=template,
            user=user,
            recipient=recipient,
            rendered_title=subject,
            rendered_body=text_body,
            status=result.status,
            is_test=is_test,
            provider_message_id=result.message_id,
            provider_response=result.response,
            error_message=result.error,
        )

    # Web Push (browser only)
    if recipient_override:
        subscription_ids = [s.strip() for s in recipient_override.split(",") if s.strip()]
    elif user:
        subscription_ids = list(
            user.push_subscriptions.filter(is_active=True).values_list("subscription_id", flat=True)
        )
    else:
        subscription_ids = []

    if not subscription_ids:
        return NotificationLog.objects.create(
            trigger=trigger,
            trigger_key=trigger_key,
            channel=channel,
            template=template,
            user=user,
            status=NotificationLog.STATUS_SKIPPED_MISSING_RECIPIENT,
            is_test=is_test,
            error_message="User has not subscribed to browser Web Push notifications.",
        )

    rendered_title = render_text(template.title or settings.APP_NAME, context, template.variable_mappings)
    rendered_body = render_text(template.body, context, template.variable_mappings)
    action_url = render_text(template.action_url, context, template.variable_mappings) if template.action_url else ""
    result = webpush_provider.send_web_push(subscription_ids, rendered_title, rendered_body, action_url)
    return NotificationLog.objects.create(
        trigger=trigger,
        trigger_key=trigger_key,
        channel=channel,
        template=template,
        user=user,
        recipient=", ".join(subscription_ids),
        rendered_title=rendered_title,
        rendered_body=rendered_body,
        status=result.status,
        is_test=is_test,
        provider_message_id=result.message_id,
        provider_response=result.response,
        error_message=result.error,
    )


def fire_trigger(trigger_key, user=None, context=None):
    trigger = Trigger.objects.filter(key=trigger_key, is_active=True).first()
    if not trigger:
        return []

    templates_by_channel = {
        t.channel: t for t in ChannelTemplate.objects.filter(trigger=trigger)
    }
    merged_context = _build_base_context(user=user, extra=context)
    logs = []
    for channel in ALL_CHANNELS:
        log = _dispatch_single(
            trigger=trigger,
            trigger_key=trigger.key,
            channel=channel,
            template=templates_by_channel.get(channel),
            context=merged_context,
            user=user,
            is_test=False,
        )
        logs.append(_serialize_log_summary(log))
    return logs


def send_test_notification(template, recipient, sample_variables=None, user=None, use_hello_world=False):
    context = dict(SAMPLE_VALUES)
    if user:
        context.update(_build_base_context(user=user))
    if sample_variables:
        for key, value in sample_variables.items():
            if value is not None and str(value) != "":
                context[key] = str(value)

    log = _dispatch_single(
        trigger=template.trigger,
        trigger_key=template.trigger.key,
        channel=template.channel,
        template=template,
        context=context,
        user=user,
        recipient_override=recipient,
        is_test=True,
        use_hello_world=use_hello_world,
    )
    return log


def sync_template_with_provider(template, push_changes=False):
    now = timezone.now()
    if template.channel == ChannelTemplate.CHANNEL_WHATSAPP:
        result = (
            whatsapp_provider.upsert_template(template)
            if push_changes
            else whatsapp_provider.sync_template(template)
        )
        if result.ok:
            template.approval_status = result.approval_status or template.approval_status
            if result.provider_template_id:
                template.provider_template_id = result.provider_template_id
            template.provider_error = result.error
            template.last_synced_at = now
        else:
            template.provider_error = result.error
        template.save()
        return result.ok, template.provider_error

    if template.channel == ChannelTemplate.CHANNEL_WEB_PUSH:
        if not push_changes:
            return True, ""
        result = webpush_provider.upsert_template(template)
        if result.ok:
            template.approval_status = result.approval_status or template.approval_status
            if result.provider_template_id:
                template.provider_template_id = result.provider_template_id
            template.provider_error = result.error
            template.last_synced_at = now
        else:
            template.provider_error = result.error
        template.save()
        return result.ok, template.provider_error

    # Email templates are stored locally and rendered dynamically at send time.
    template.approval_status = ChannelTemplate.APPROVAL_APPROVED
    template.provider_error = ""
    template.last_synced_at = now
    template.save()
    return True, ""


def get_provider_status():
    return {
        "dry_run": settings.NOTIFICATION_DRY_RUN,
        "whatsapp": {
            "configured": whatsapp_provider.is_configured(),
            "template_sync_configured": whatsapp_provider.is_configured(require_waba=True),
        },
        "email": {
            "provider": email_provider.detect_provider(),
            "configured": email_provider.is_configured(),
        },
        "web_push": {
            "configured": webpush_provider.is_configured(),
        },
    }


def check_inactive_users():
    now = timezone.now()
    one_day_ago = now - timedelta(days=1)
    seven_days_ago = now - timedelta(days=7)

    results = {"inactive_1d": 0, "inactive_7d": 0, "logs": []}

    users = User.objects.filter(is_active=True, last_seen_at__isnull=False)
    for user in users:
        last_seen = user.last_seen_at

        # Prefer the 7-day trigger if the user qualifies and hasn't been notified in this cycle.
        if last_seen <= seven_days_ago:
            if not user.last_inactive_7d_notified_at or user.last_inactive_7d_notified_at < last_seen:
                logs = fire_trigger(
                    "inactive_7d",
                    user=user,
                    context={"days_inactive": str((now - last_seen).days)},
                )
                user.last_inactive_7d_notified_at = now
                user.last_inactive_1d_notified_at = now
                user.save(update_fields=["last_inactive_7d_notified_at", "last_inactive_1d_notified_at"])
                results["inactive_7d"] += 1
                results["logs"].extend(logs)
            continue

        if last_seen <= one_day_ago:
            if not user.last_inactive_1d_notified_at or user.last_inactive_1d_notified_at < last_seen:
                logs = fire_trigger(
                    "inactive_1d",
                    user=user,
                    context={"days_inactive": str((now - last_seen).days)},
                )
                user.last_inactive_1d_notified_at = now
                user.save(update_fields=["last_inactive_1d_notified_at"])
                results["inactive_1d"] += 1
                results["logs"].extend(logs)

    return results
