"""Transactional email through Resend; delivery failures never undo an order."""
import asyncio
import logging
import os
import uuid
from urllib.parse import urlsplit

import requests

from database import db
from rpiprint_service import FAILED_STATES

logger = logging.getLogger(__name__)
DEFAULT_ADMIN_EMAIL = "storieswewrote777@gmail.com"


def is_configured() -> bool:
    return bool(
        (os.environ.get("RESEND_API_KEY") or "").strip()
        and sender_email()
    )


def admin_email() -> str:
    return (
        (os.environ.get("ADMIN_NOTIFICATION_EMAIL") or "").strip()
        or (os.environ.get("ADMIN_EMAIL_FOR_NOTIFICATIONS") or "").strip()
        or DEFAULT_ADMIN_EMAIL
    )


def sender_email() -> str:
    return (
        (os.environ.get("RESEND_FROM_EMAIL") or "").strip()
        or (os.environ.get("SMTP_FROM_EMAIL") or "").strip()
    )


async def send_email(to: str, subject: str, text: str, *, idempotency_key=None, reply_to=None, sender=None) -> bool:
    if not is_configured() or not to:
        return False
    headers = {"Authorization": "Bearer " + os.environ["RESEND_API_KEY"].strip()}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    payload = {
        "from": sender or sender_email(),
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
    subject = (message.get("subject") or "New message").replace("\r", " ").replace("\n", " ")
    return await send_email(
        admin_email(), f"Support: {subject}",
        f"From: {message['name']} <{message['email']}>\n\n{message['message']}",
        idempotency_key=f"support-{message_id}", reply_to=message["email"],
    )


async def send_support_reply(
    customer_email: str,
    customer_name: str,
    subject: str,
    original_message: str,
    reply_text: str,
) -> bool:
    """Send support reply email to customer with contact information."""
    if not is_configured():
        logger.warning("Email service not configured; skipping support reply")
        return False
    
    text = f"""Hi {customer_name},

Thank you for contacting Stories We Wrote! We've reviewed your message and have a response below.

---

YOUR MESSAGE
Subject: {subject}
{original_message}

---

OUR REPLY

{reply_text}

---

NEED TO REACH US?

⚠️ Please note: This email address does not receive replies. If you have any follow-up questions, please send an email directly to:

📧 storieswewrote777@gmail.com

We'll be happy to help!

Best regards,
Stories We Wrote Support Team
storieswewrote.com
"""
    
    return await send_email(
        customer_email,
        f"Re: {subject}",
        text,
        idempotency_key=f"reply-{customer_email}-{uuid.uuid4()}",
        reply_to=admin_email(),
    )


async def notify_order(order_id, status: str, *, collection=None, email=None) -> None:
    if not is_configured():
        return
    status = status.upper()
    if status in FAILED_STATES or status == "NEEDS_REVIEW":
        kind, subject = "issue", "Your storybook print order needs attention"
    elif status in {"SHIPPED", "DISPATCHED", "IN_TRANSIT", "FULFILLED", "COMPLETE", "COMPLETED"}:
        kind, subject = "shipped", "Your storybook has shipped"
    elif status == "PAID":
        kind, subject = "paid", "Your storybook payment is confirmed"
    else:
        kind, subject = "placed", "Your storybook order was submitted"
    try:
        collection = collection if collection is not None else db.print_orders
        order = await collection.find_one({"_id": order_id})
        if not order:
            return
        customer_order_id = order.get("orderId") or order.get("order_id") or str(order_id)
        text = f"Order: {customer_order_id}\nStatus: {status}\n"
        if kind == "placed":
            text += "Submitted to RPI Print. Print-file validation is still pending.\n"
        elif kind == "paid":
            text += f"Storybook: {order.get('storybook_title') or 'Your storybook'}\n"
            if order.get("amount") is not None:
                text += f"Paid: USD {order['amount']:.2f}\n"
            text += "Review and approve your completed book before submitting it for print.\n"
        elif kind == "issue":
            text += "Please contact support; do not place a duplicate order.\n"
        tracking = order.get("trackingInfo") or order.get("tracking_info") or {}
        number = tracking.get("tracking_number") or tracking.get("number")
        if number:
            text += f"Tracking number: {number}\n"
        tracking_url = str(tracking.get("tracking_url") or tracking.get("url") or "")
        if urlsplit(tracking_url).scheme in {"http", "https"}:
            text += f"Tracking URL: {tracking_url}\n"
        if tracking.get("carrier"):
            text += f"Carrier: {tracking['carrier']}\n"
        recipients = {"customer": email or order.get("email", "")}
        if kind != "shipped":
            recipients["admin"] = admin_email()
        for audience, recipient in recipients.items():
            if audience == "admin" and recipient == recipients["customer"]:
                continue
            marker = f"{kind}_{audience}"
            if not recipient or marker in order.get("email_notifications", {}):
                continue
            payload = order.get("email_notification_payloads", {}).get(marker)
            if not payload:
                field = f"email_notification_payloads.{marker}"
                await collection.update_one(
                    {"_id": order_id, field: {"$exists": False}},
                    {"$set": {field: {
                        "to": recipient, "subject": subject, "text": text,
                        "sender": sender_email(),
                    }}},
                )
                # Concurrent callbacks must reuse the first stored body for this key,
                # even when status or tracking has changed after a delivery timeout.
                saved = await collection.find_one({"_id": order_id})
                if not saved or marker in saved.get("email_notifications", {}):
                    continue
                payload = saved["email_notification_payloads"][marker]
            if await send_email(
                payload["to"], payload["subject"], payload["text"], sender=payload["sender"],
                idempotency_key=f"{'payment' if kind == 'paid' else 'print'}-{order_id}-{marker}",
            ):
                await collection.update_one(
                    {"_id": order_id},
                    {"$set": {f"email_notifications.{marker}": True}},
                )
    except Exception:  # noqa: BLE001
        logger.exception("Could not send print-order notification")


async def notify_paid(order: dict, database) -> None:
    if not is_configured():
        return
    try:
        from bson import ObjectId
        user_id = order.get("user_id", "")
        user = await database.users.find_one({"_id": ObjectId(user_id)}) if ObjectId.is_valid(user_id) else None
        if user and user.get("email"):
            await notify_order(order["_id"], "PAID", collection=database.orders, email=user["email"])
    except Exception:
        logger.exception("Could not send payment notification")
