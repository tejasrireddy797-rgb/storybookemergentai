import html
import logging
import os
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

DEFAULT_ADMIN_EMAIL = "storieswewrote777@gmail.com"


def _admin_email() -> str:
    return (os.environ.get("ADMIN_EMAIL_FOR_NOTIFICATIONS") or "").strip() or DEFAULT_ADMIN_EMAIL


def send_email(to: str | list[str], subject: str, body: str) -> bool:
    api_key = (os.environ.get("RESEND_API_KEY") or "").strip()
    if not api_key:
        logger.info("email notification skipped: RESEND_API_KEY is not configured")
        return False
    try:
        import resend

        resend.api_key = api_key
        resend.Emails.send({
            "from": (os.environ.get("SMTP_FROM_EMAIL") or "").strip() or DEFAULT_ADMIN_EMAIL,
            "to": [to] if isinstance(to, str) else to,
            "subject": subject,
            "html": body,
        })
        return True
    except Exception:  # noqa: BLE001
        logger.exception("Resend email delivery failed")
        return False


def send_contact_notification(name: str, email: str, subject: str, message: str) -> bool:
    content = (
        f"<p><strong>From:</strong> {html.escape(name)} ({html.escape(email)})</p>"
        f"<p><strong>Subject:</strong> {html.escape(subject or 'No subject')}</p>"
        f"<p>{html.escape(message).replace(chr(10), '<br>')}</p>"
    )
    return send_email(
        _admin_email(),
        f"Customer support: {(subject or 'New contact message').replace(chr(10), ' ').replace(chr(13), ' ')}",
        content,
    )


def _send_to_recipients(recipients: list[str], subject: str, content: str) -> bool:
    results = [send_email(recipient, subject, content) for recipient in recipients]
    return all(results)


def send_order_confirmation(email: str, order_id: str, title: str) -> bool:
    recipients = list(dict.fromkeys([
        _admin_email(),
        email,
    ]))
    return _send_to_recipients(
        recipients,
        "New Stories We Wrote order confirmed",
        f"<p>Thank you for your order{f' for {html.escape(title)}' if title else ''}.</p>"
        f"<p>Order reference: {html.escape(order_id)}</p>"
        "<p>We will email you again when your Storybook ships.</p>",
    )


def send_shipment_notification(email: str, order_id: str, tracking_info: dict) -> bool:
    raw_url = str(tracking_info.get("tracking_url") or tracking_info.get("url") or "")
    tracking_url = html.escape(raw_url) if urlsplit(raw_url).scheme in {"http", "https"} else ""
    tracking_number = html.escape(str(tracking_info.get("tracking_number") or tracking_info.get("number") or ""))
    tracking = f'<p>Tracking: <a href="{tracking_url}">{tracking_number or tracking_url}</a></p>' if tracking_url else (
        f"<p>Tracking number: {tracking_number}</p>" if tracking_number else ""
    )
    return send_email(
        email,
        "Your Stories We Wrote order has shipped",
        f"<p>Your Storybook order {html.escape(order_id)} is on its way.</p>{tracking}",
    )


def send_order_issue_notification(email: str, order_id: str, message: str) -> bool:
    admin_email = _admin_email()
    content = (
        f"<p>There is an issue with Stories We Wrote order {html.escape(order_id)}.</p>"
        f"<p>{html.escape(message or 'Please review this order in the admin dashboard.')}</p>"
    )
    recipients = list(dict.fromkeys([admin_email, email]))
    return _send_to_recipients(recipients, f"Order issue: {order_id}", content)
