import html
import re

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
POSITIONAL_PATTERN = re.compile(r"\{\{\s*(\d+)\s*\}\}")

SAMPLE_VALUES = {
    "user_name": "Pankaj",
    "user_email": "pankaj@example.com",
    "phone": "+919876543210",
    "app_name": "NotifyHub",
    "login_time": "20 Dec 2026, 08:30 PM",
    "logout_time": "20 Dec 2026, 09:00 PM",
    "days_inactive": "7",
    "order_id": "ORD-A1B2C3D4",
    "item_name": "Live Band Booking",
    "amount": "INR 25000.00",
    "reset_url": "https://example.com/reset-password?token=sample-token",
    "expiry_minutes": "30",
}


def extract_positional_indices(text):
    seen = set()
    ordered = []
    for match in POSITIONAL_PATTERN.findall(text or ""):
        if match not in seen:
            seen.add(match)
            ordered.append(match)
    return sorted(ordered, key=lambda item: int(item))


def resolve_positional_values(text, variable_mappings, context):
    indices = extract_positional_indices(text)
    mappings = variable_mappings or {}
    values = []
    for idx in indices:
        var_name = mappings.get(str(idx), "")
        if var_name and var_name in context and context[var_name] is not None:
            values.append(str(context[var_name]))
        elif str(idx) in context and context[str(idx)] is not None:
            values.append(str(context[str(idx)]))
        else:
            values.append(str(SAMPLE_VALUES.get(var_name, "-")))
    return values


def render_text(text, context, variable_mappings=None, escape_html=False):
    if not text:
        return ""
    mappings = variable_mappings or {}

    def replace(match):
        token = match.group(1)
        if token.isdigit():
            mapped_key = mappings.get(token, token)
            value = context.get(mapped_key, context.get(token, ""))
        else:
            mapped_key = mappings.get(token, token)
            value = context.get(token, context.get(mapped_key, ""))
        rendered = "" if value is None else str(value)
        return html.escape(rendered) if escape_html else rendered

    return PLACEHOLDER_PATTERN.sub(replace, text)


def plain_to_html(text):
    escaped = html.escape(text or "")
    paragraphs = [p.strip().replace("\n", "<br/>") for p in escaped.split("\n\n") if p.strip()]
    body_html = "".join(f"<p style='margin:0 0 12px;line-height:1.55;'>{p}</p>" for p in paragraphs)
    return (
        "<div style='font-family:Inter,Arial,sans-serif;color:#111827;font-size:15px;"
        "max-width:560px;margin:0 auto;padding:24px;border:1px solid #e5e7eb;border-radius:8px;'>"
        f"{body_html}</div>"
    )


def build_email_html(raw_body, context, variable_mappings=None):
    escaped_body = render_text(raw_body, context, variable_mappings=variable_mappings, escape_html=True)
    paragraphs = [p.strip().replace("\n", "<br/>") for p in escaped_body.split("\n\n") if p.strip()]
    if not paragraphs:
        paragraphs = [escaped_body]
    body_html = "".join(f"<p style='margin:0 0 12px;line-height:1.55;'>{p}</p>" for p in paragraphs)
    return (
        "<div style='font-family:Inter,Arial,sans-serif;color:#111827;font-size:15px;"
        "max-width:560px;margin:0 auto;padding:24px;border:1px solid #e5e7eb;border-radius:8px;'>"
        f"{body_html}</div>"
    )
