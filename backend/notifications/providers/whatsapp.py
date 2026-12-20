import re

import requests
from django.conf import settings

from notifications.rendering import SAMPLE_VALUES, extract_positional_indices

from .base import ProviderResult, TemplateSyncResult

REQUEST_TIMEOUT = 15


def is_configured(require_waba=False):
    base_ok = bool(settings.WHATSAPP_ACCESS_TOKEN and settings.PHONE_NUMBER_ID)
    if require_waba:
        return base_ok and bool(settings.WHATSAPP_BUSINESS_ACCOUNT_ID)
    return base_ok


def _graph_url(path):
    version = settings.WHATSAPP_API_VERSION or "v22.0"
    return f"https://graph.facebook.com/{version}/{path.lstrip('/')}"


def _headers():
    return {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


def _extract_error(response):
    try:
        payload = response.json()
    except ValueError:
        return response.text[:400] or f"HTTP {response.status_code}"
    err = payload.get("error")
    if isinstance(err, dict):
        msg = err.get("error_user_msg") or err.get("message") or str(err)
        code = err.get("code")
        return f"Meta error {code}: {msg}" if code else msg
    return str(payload)[:400]


def _digits_only(phone):
    return re.sub(r"\D", "", phone or "")


def _build_components(template):
    components = []
    header_text = (template.title or "").strip()
    if header_text:
        header_indices = extract_positional_indices(header_text)
        header_component = {"type": "HEADER", "format": "TEXT", "text": header_text}
        if header_indices:
            samples = [
                str(SAMPLE_VALUES.get((template.variable_mappings or {}).get(i, ""), f"Sample{i}"))
                for i in header_indices
            ]
            header_component["example"] = {"header_text": samples}
        components.append(header_component)

    body_text = (template.body or "").strip()
    body_indices = extract_positional_indices(body_text)
    body_component = {"type": "BODY", "text": body_text}
    if body_indices:
        samples = [
            str(SAMPLE_VALUES.get((template.variable_mappings or {}).get(i, ""), f"Sample{i}"))
            for i in body_indices
        ]
        body_component["example"] = {"body_text": [samples]}
    components.append(body_component)

    footer_text = (template.footer or "").strip()
    if footer_text:
        components.append({"type": "FOOTER", "text": footer_text})
    return components


def upsert_template(template):
    if settings.NOTIFICATION_DRY_RUN:
        return TemplateSyncResult(
            ok=True,
            approval_status="PENDING",
            provider_template_id=template.provider_template_id or f"dry_{template.provider_template_name}",
            response={"dry_run": True, "name": template.provider_template_name},
        )

    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_BUSINESS_ACCOUNT_ID:
        return TemplateSyncResult(
            ok=False,
            error="WHATSAPP_ACCESS_TOKEN and WHATSAPP_BUSINESS_ACCOUNT_ID are required to sync templates with Meta.",
        )

    components = _build_components(template)
    try:
        if template.provider_template_id:
            url = _graph_url(template.provider_template_id)
            resp = requests.post(url, headers=_headers(), json={"components": components}, timeout=REQUEST_TIMEOUT)
            if resp.ok:
                data = resp.json()
                return TemplateSyncResult(
                    ok=True,
                    approval_status="PENDING",
                    provider_template_id=template.provider_template_id,
                    response=data,
                )
            return TemplateSyncResult(ok=False, error=_extract_error(resp))

        url = _graph_url(f"{settings.WHATSAPP_BUSINESS_ACCOUNT_ID}/message_templates")
        payload = {
            "name": template.provider_template_name,
            "language": template.language or "en_US",
            "category": template.category or "UTILITY",
            "components": components,
        }
        resp = requests.post(url, headers=_headers(), json=payload, timeout=REQUEST_TIMEOUT)
        if resp.ok:
            data = resp.json()
            return TemplateSyncResult(
                ok=True,
                approval_status=str(data.get("status", "PENDING")).upper(),
                provider_template_id=str(data.get("id", "")),
                response=data,
            )

        err_text = _extract_error(resp)
        # If template already exists on Meta with this name, fetch its current state.
        if "already exists" in err_text.lower() or "2388024" in err_text:
            return sync_template(template)
        return TemplateSyncResult(ok=False, error=err_text)
    except requests.RequestException as exc:
        return TemplateSyncResult(ok=False, error=f"Meta API connection failed: {exc}")


def sync_template(template):
    if settings.NOTIFICATION_DRY_RUN:
        return TemplateSyncResult(
            ok=True,
            approval_status="APPROVED",
            provider_template_id=template.provider_template_id or f"dry_{template.provider_template_name}",
            response={"dry_run": True, "status": "APPROVED"},
        )

    if not settings.WHATSAPP_ACCESS_TOKEN:
        return TemplateSyncResult(ok=False, error="WHATSAPP_ACCESS_TOKEN is not configured.")

    try:
        if template.provider_template_id and not template.provider_template_id.startswith("dry_"):
            url = _graph_url(
                f"{template.provider_template_id}?fields=id,name,status,category,language,rejected_reason"
            )
            resp = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
            if resp.ok:
                data = resp.json()
                rejected = data.get("rejected_reason")
                error_msg = f"Rejected reason: {rejected}" if rejected and rejected != "NONE" else ""
                return TemplateSyncResult(
                    ok=True,
                    approval_status=str(data.get("status", "PENDING")).upper(),
                    provider_template_id=str(data.get("id", template.provider_template_id)),
                    response=data,
                    error=error_msg,
                )

        if not settings.WHATSAPP_BUSINESS_ACCOUNT_ID:
            return TemplateSyncResult(
                ok=False,
                error="WHATSAPP_BUSINESS_ACCOUNT_ID is required to look up templates by name.",
            )

        url = _graph_url(
            f"{settings.WHATSAPP_BUSINESS_ACCOUNT_ID}/message_templates?name={template.provider_template_name}"
        )
        resp = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
        if not resp.ok:
            return TemplateSyncResult(ok=False, error=_extract_error(resp))

        data = resp.json()
        items = data.get("data") or []
        if not items:
            return TemplateSyncResult(
                ok=False,
                error=f"Template '{template.provider_template_name}' was not found on Meta.",
            )

        matched = next(
            (item for item in items if item.get("language") == template.language),
            items[0],
        )
        rejected = matched.get("rejected_reason")
        error_msg = f"Rejected reason: {rejected}" if rejected and rejected != "NONE" else ""
        return TemplateSyncResult(
            ok=True,
            approval_status=str(matched.get("status", "PENDING")).upper(),
            provider_template_id=str(matched.get("id", "")),
            response=matched,
            error=error_msg,
        )
    except requests.RequestException as exc:
        return TemplateSyncResult(ok=False, error=f"Meta API connection failed: {exc}")


def send_template_message(recipient_phone, template_name, language_code="en_US", body_params=None, header_params=None):
    to_digits = _digits_only(recipient_phone)
    if not to_digits:
        return ProviderResult(ok=False, status="FAILED", error="Recipient phone number is empty or invalid.")

    template_payload = {
        "name": template_name,
        "language": {"code": language_code or "en_US"},
    }
    components = []
    if header_params:
        components.append(
            {
                "type": "header",
                "parameters": [{"type": "text", "text": str(v)} for v in header_params],
            }
        )
    if body_params:
        components.append(
            {
                "type": "body",
                "parameters": [{"type": "text", "text": str(v)} for v in body_params],
            }
        )
    if components:
        template_payload["components"] = components

    payload = {
        "messaging_product": "whatsapp",
        "to": to_digits,
        "type": "template",
        "template": template_payload,
    }

    if settings.NOTIFICATION_DRY_RUN:
        return ProviderResult(
            ok=True,
            status="SIMULATED",
            message_id=f"dry-wa-{template_name}",
            response={"dry_run": True, "payload": payload},
        )

    if not is_configured():
        return ProviderResult(
            ok=False,
            status="FAILED",
            error="WHATSAPP_ACCESS_TOKEN and PHONE_NUMBER_ID are not configured.",
        )

    try:
        resp = requests.post(
            _graph_url(f"{settings.PHONE_NUMBER_ID}/messages"),
            headers=_headers(),
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )
        if not resp.ok:
            return ProviderResult(ok=False, status="FAILED", error=_extract_error(resp))
        data = resp.json()
        messages = data.get("messages") or []
        msg_id = messages[0].get("id", "") if messages else ""
        return ProviderResult(ok=True, status="SENT", message_id=msg_id, response=data)
    except requests.RequestException as exc:
        return ProviderResult(ok=False, status="FAILED", error=f"Meta API request failed: {exc}")
