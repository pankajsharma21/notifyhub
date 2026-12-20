import requests
from django.conf import settings

from .base import ProviderResult

REQUEST_TIMEOUT = 15


def detect_provider():
    configured = settings.EMAIL_PROVIDER
    if configured in ("postmark", "brevo", "resend"):
        return configured
    if settings.BREVO_API_KEY and settings.BREVO_FROM_EMAIL:
        return "brevo"
    if settings.RESEND_API_KEY and settings.RESEND_FROM_EMAIL:
        return "resend"
    if settings.POSTMARKAPP_TOKEN and settings.POSTMARK_FROM_EMAIL:
        return "postmark"
    return "brevo"


def is_configured():
    provider = detect_provider()
    if provider == "postmark":
        return bool(settings.POSTMARKAPP_TOKEN and settings.POSTMARK_FROM_EMAIL)
    if provider == "resend":
        return bool(settings.RESEND_API_KEY and settings.RESEND_FROM_EMAIL)
    return bool(settings.BREVO_API_KEY and settings.BREVO_FROM_EMAIL)


def _error_from_response(resp, provider):
    try:
        data = resp.json()
        message = data.get("Message") or data.get("message") or str(data)
    except ValueError:
        message = resp.text[:400] or f"HTTP {resp.status_code}"
    return f"{provider.title()} error ({resp.status_code}): {message}"


def _send_postmark(to_email, subject, text_body, html_body):
    if not settings.POSTMARKAPP_TOKEN or not settings.POSTMARK_FROM_EMAIL:
        return ProviderResult(
            ok=False,
            status="FAILED",
            error="POSTMARKAPP_TOKEN and POSTMARK_FROM_EMAIL are not configured.",
        )
    payload = {
        "From": f"{settings.EMAIL_FROM_NAME} <{settings.POSTMARK_FROM_EMAIL}>",
        "To": to_email,
        "Subject": subject,
        "TextBody": text_body,
        "HtmlBody": html_body,
        "MessageStream": "outbound",
    }
    resp = requests.post(
        "https://api.postmarkapp.com/email",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Postmark-Server-Token": settings.POSTMARKAPP_TOKEN,
        },
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )
    if not resp.ok:
        return ProviderResult(ok=False, status="FAILED", error=_error_from_response(resp, "postmark"))
    data = resp.json()
    return ProviderResult(ok=True, status="SENT", message_id=str(data.get("MessageID", "")), response=data)


def _send_brevo(to_email, subject, text_body, html_body):
    if not settings.BREVO_API_KEY or not settings.BREVO_FROM_EMAIL:
        return ProviderResult(
            ok=False,
            status="FAILED",
            error="BREVO_API_KEY and BREVO_FROM_EMAIL are not configured.",
        )
    payload = {
        "sender": {"name": settings.EMAIL_FROM_NAME, "email": settings.BREVO_FROM_EMAIL},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": text_body,
        "htmlContent": html_body,
    }
    resp = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={
            "accept": "application/json",
            "content-type": "application/json",
            "api-key": settings.BREVO_API_KEY,
        },
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )
    if not resp.ok:
        return ProviderResult(ok=False, status="FAILED", error=_error_from_response(resp, "brevo"))
    data = resp.json()
    return ProviderResult(ok=True, status="SENT", message_id=str(data.get("messageId", "")), response=data)


def _send_resend(to_email, subject, text_body, html_body):
    if not settings.RESEND_API_KEY or not settings.RESEND_FROM_EMAIL:
        return ProviderResult(
            ok=False,
            status="FAILED",
            error="RESEND_API_KEY and RESEND_FROM_EMAIL are not configured.",
        )
    payload = {
        "from": f"{settings.EMAIL_FROM_NAME} <{settings.RESEND_FROM_EMAIL}>",
        "to": [to_email],
        "subject": subject,
        "text": text_body,
        "html": html_body,
    }
    resp = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )
    if not resp.ok:
        return ProviderResult(ok=False, status="FAILED", error=_error_from_response(resp, "resend"))
    data = resp.json()
    return ProviderResult(ok=True, status="SENT", message_id=str(data.get("id", "")), response=data)


def send_email(to_email, subject, text_body, html_body):
    provider = detect_provider()
    if settings.NOTIFICATION_DRY_RUN:
        return ProviderResult(
            ok=True,
            status="SIMULATED",
            message_id=f"dry-email-{provider}",
            response={"dry_run": True, "provider": provider, "to": to_email, "subject": subject},
        )

    if not to_email:
        return ProviderResult(ok=False, status="FAILED", error="Recipient email is empty.")

    try:
        if provider == "postmark":
            return _send_postmark(to_email, subject, text_body, html_body)
        if provider == "resend":
            return _send_resend(to_email, subject, text_body, html_body)
        return _send_brevo(to_email, subject, text_body, html_body)
    except requests.RequestException as exc:
        return ProviderResult(ok=False, status="FAILED", error=f"{provider.title()} request failed: {exc}")
