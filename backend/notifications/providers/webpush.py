import requests
from django.conf import settings

from .base import ProviderResult, TemplateSyncResult

REQUEST_TIMEOUT = 15
ONESIGNAL_BASE = "https://api.onesignal.com"


def is_configured():
    return bool(settings.ONESIGNAL_APP_ID and settings.ONESIGNAL_REST_API_KEY)


def _headers():
    return {
        "Authorization": f"Key {settings.ONESIGNAL_REST_API_KEY}",
        "Content-Type": "application/json",
    }


def _extract_error(resp):
    try:
        data = resp.json()
        errors = data.get("errors")
        if errors:
            return str(errors)
        return str(data)[:400]
    except ValueError:
        return resp.text[:400] or f"HTTP {resp.status_code}"


def upsert_template(template):
    if settings.NOTIFICATION_DRY_RUN:
        return TemplateSyncResult(
            ok=True,
            approval_status="APPROVED",
            provider_template_id=template.provider_template_id or f"dry_os_{template.trigger.key}",
            response={"dry_run": True, "isAnyWeb": True, "isIos": False, "isAndroid": False},
        )

    if not is_configured():
        return TemplateSyncResult(
            ok=True,
            approval_status="LOCAL_ONLY",
            error="ONESIGNAL_APP_ID / ONESIGNAL_REST_API_KEY not set; template saved locally.",
        )

    payload = {
        "app_id": settings.ONESIGNAL_APP_ID,
        "name": template.provider_template_name or f"{template.trigger.name} (Web Push)",
        "headings": {"en": template.title or template.trigger.name},
        "contents": {"en": template.body},
        "isAnyWeb": bool(template.web_enabled),
        "isIos": bool(template.ios_enabled),
        "isAndroid": bool(template.android_enabled),
    }

    try:
        if template.provider_template_id and not template.provider_template_id.startswith("dry_"):
            url = f"{ONESIGNAL_BASE}/templates/{template.provider_template_id}"
            resp = requests.patch(url, headers=_headers(), json=payload, timeout=REQUEST_TIMEOUT)
        else:
            url = f"{ONESIGNAL_BASE}/templates"
            resp = requests.post(url, headers=_headers(), json=payload, timeout=REQUEST_TIMEOUT)

        if not resp.ok:
            return TemplateSyncResult(ok=False, error=_extract_error(resp))
        data = resp.json()
        return TemplateSyncResult(
            ok=True,
            approval_status="APPROVED",
            provider_template_id=str(data.get("id", template.provider_template_id)),
            response=data,
        )
    except requests.RequestException as exc:
        return TemplateSyncResult(ok=False, error=f"OneSignal request failed: {exc}")


def send_web_push(subscription_ids, title, body, url=""):
    clean_ids = [sid.strip() for sid in (subscription_ids or []) if sid and sid.strip()]
    if not clean_ids:
        return ProviderResult(ok=False, status="FAILED", error="No browser subscription ID provided.")

    payload = {
        "app_id": settings.ONESIGNAL_APP_ID or "dry-run-app",
        "target_channel": "push",
        "include_subscription_ids": clean_ids,
        "headings": {"en": title or "Notification"},
        "contents": {"en": body},
    }
    if url and (url.startswith("http://") or url.startswith("https://")):
        payload["url"] = url

    if settings.NOTIFICATION_DRY_RUN:
        return ProviderResult(
            ok=True,
            status="SIMULATED",
            message_id=f"dry-push-{clean_ids[0][:8]}",
            response={"dry_run": True, "payload": payload},
        )

    if not is_configured():
        return ProviderResult(
            ok=False,
            status="FAILED",
            error="ONESIGNAL_APP_ID and ONESIGNAL_REST_API_KEY are not configured.",
        )

    try:
        resp = requests.post(
            f"{ONESIGNAL_BASE}/notifications",
            headers=_headers(),
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        if not resp.ok:
            return ProviderResult(ok=False, status="FAILED", error=_extract_error(resp))
        data = resp.json()
        if data.get("errors") and not data.get("id"):
            return ProviderResult(ok=False, status="FAILED", error=str(data["errors"]), response=data)
        return ProviderResult(ok=True, status="SENT", message_id=str(data.get("id", "")), response=data)
    except requests.RequestException as exc:
        return ProviderResult(ok=False, status="FAILED", error=f"OneSignal request failed: {exc}")
