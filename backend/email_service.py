"""Transactional email through Resend; delivery failures never undo an order."""
import asyncio
import logging
import os

import requests

from database import db
from rpiprint_service import FAILED_STATES

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(
        (os.environ.get("RESEND_API_KEY") or "").strip()
        and (os.environ.get("RESEND_FROM_EMAIL") or "").strip()
    )


def admin_email() -> str:
    return (os.environ.get("ADMIN_NOTIFICATION_EMAIL") or "").strip()


async def send_email(to: str, subject: str, text: str, *, idempotency_key=None, reply_to=None, sender=None) -> bool:
    if not is_configured() or not to:
        return False
    headers = {"Authorization": "Bearer " + os.environ["RESEND_API_KEY"].strip()}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    payload = {
        "from": sender or os.environ["RESEND_FROM_EMAIL"].strip(),
        "to": [to],
        "subject": subject,
        "text": text,
    }
    if reply_to:
        payload["reply_to"] = reply_to
    try:
        response = await asyncio.to_thread(
            requests.post, "https://api.resend.com/emails",
            headers=headers, json=payload, timeout=15,
        )
        if 200 <= response.status_code < 300:
            return True
        logger.warning("Resend delivery failed (HTTP %s)", response.status_code)
    except requests.RequestException:
        logger.warning("Resend delivery unavailable")
    return False


async def notify_support(message: dict, message_id: str) -> bool:
    return await send_email(
        admin_email(), f"Support: {message.get('subject') or 'New message'}",
        f"From: {message['name']} <{message['email']}>\n\n{message['message']}",
        idempotency_key=f"support-{message_id}", reply_to=message["email"],
    )


async def notify_order(order_id, status: str) -> None:
    if not is_configured():
        return
    status = status.upper()
    if status in FAILED_STATES or status == "NEEDS_REVIEW":
        kind, subject = "issue", "Your storybook print order needs attention"
    elif status in {"SHIPPED", "DISPATCHED", "IN_TRANSIT"}:
        kind, subject = "shipped", "Your storybook has shipped"
    else:
        kind, subject = "placed", "Your storybook order was submitted"
    try:
        order = await db.print_orders.find_one({"_id": order_id})
        if not order:
            return
        customer_order_id = order.get("orderId") or order.get("order_id") or str(order_id)
        text = f"Order: {customer_order_id}\nStatus: {status}\n"
        if kind == "placed":
            text += "Submitted to RPI Print. Print-file validation is still pending.\n"
        elif kind == "issue":
            text += "Please contact support; do not place a duplicate order.\n"
        tracking = order.get("trackingInfo") or order.get("tracking_info") or {}
        if tracking.get("tracking_number"):
            text += f"Tracking number: {tracking['tracking_number']}\n"
        if tracking.get("carrier"):
            text += f"Carrier: {tracking['carrier']}\n"
        recipients = {"customer": order.get("email", "")}
        if kind != "shipped":
            recipients["admin"] = admin_email()
        for audience, recipient in recipients.items():
            marker = f"{kind}_{audience}"
            if not recipient or marker in order.get("email_notifications", {}):
                continue
            payload = order.get("email_notification_payloads", {}).get(marker)
            if not payload:
                field = f"email_notification_payloads.{marker}"
                await db.print_orders.update_one(
                    {"_id": order_id, field: {"$exists": False}},
                    {"$set": {field: {
                        "to": recipient, "subject": subject, "text": text,
                        "sender": os.environ["RESEND_FROM_EMAIL"].strip(),
                    }}},
                )
                # Concurrent callbacks must reuse the first stored body for this key,
                # even when status or tracking has changed after a delivery timeout.
                saved = await db.print_orders.find_one({"_id": order_id})
                if not saved or marker in saved.get("email_notifications", {}):
                    continue
                payload = saved["email_notification_payloads"][marker]
            if await send_email(
                payload["to"], payload["subject"], payload["text"], sender=payload["sender"],
                idempotency_key=f"print-{order_id}-{marker}",
            ):
                await db.print_orders.update_one(
                    {"_id": order_id},
                    {"$set": {f"email_notifications.{marker}": True}},
                )
    except Exception:  # noqa: BLE001
        logger.exception("Could not send print-order notification")
