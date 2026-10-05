import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import requests

import email_service


def _configure(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "test-resend-key")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "Books <noreply@example.com>")
    monkeypatch.setenv("ADMIN_NOTIFICATION_EMAIL", "admin@example.com")


def test_email_not_configured_without_sender(monkeypatch):
    _configure(monkeypatch)
    monkeypatch.delenv("RESEND_FROM_EMAIL")
    assert not email_service.is_configured()
    assert not asyncio.run(email_service.send_email("customer@example.com", "Order", "Text"))


def test_resend_request_uses_plain_text_and_idempotency_key(monkeypatch):
    _configure(monkeypatch)
    captured = {}

    def post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr(email_service.requests, "post", post)
    assert asyncio.run(email_service.send_email(
        "customer@example.com", "Support reply", "<script>untrusted text</script>",
        idempotency_key="reply-123", reply_to="admin@example.com",
    ))
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"]["Authorization"].split() == ["Bearer", "test-resend-key"]
    assert captured["headers"]["Idempotency-Key"] == "reply-123"
    assert captured["json"]["text"] == "<script>untrusted text</script>"
    assert "html" not in captured["json"]
    assert captured["json"]["reply_to"] == "admin@example.com"
    assert captured["timeout"] == 15


@pytest.mark.parametrize("failure", [429, 500, requests.Timeout("timeout")])
def test_email_provider_failure_is_nonfatal(monkeypatch, failure):
    _configure(monkeypatch)

    def post(*args, **kwargs):
        if isinstance(failure, Exception):
            raise failure
        return SimpleNamespace(status_code=failure)

    monkeypatch.setattr(email_service.requests, "post", post)
    assert not asyncio.run(email_service.send_email("customer@example.com", "Order", "Text"))


@pytest.mark.parametrize("status, audience", [
    ("RECEIVED", ["customer", "admin"]),
    ("SHIPPED", ["customer"]),
    ("FAILED", ["customer", "admin"]),
    ("NEEDS_REVIEW", ["customer", "admin"]),
])
def test_order_notifications_recipients_and_deduplication(monkeypatch, status, audience):
    _configure(monkeypatch)
    order = {
        "_id": "order-1", "orderId": "print-1", "email": "customer@example.com",
        "trackingInfo": {"tracking_number": "tracking-1", "carrier": "UPS"},
        "email_notifications": {},
    }

    async def update(query, changes):
        for key, value in changes["$set"].items():
            collection, marker = key.split(".", 1)
            if collection == "email_notification_payloads":
                order.setdefault(collection, {}).setdefault(marker, value)
            else:
                order.setdefault(collection, {})[marker] = value

    monkeypatch.setattr(email_service, "db", SimpleNamespace(print_orders=SimpleNamespace(
        find_one=AsyncMock(return_value=order), update_one=update,
    )))
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(email_service, "send_email", send)
    asyncio.run(email_service.notify_order("order-1", status))
    assert [call.args[0] for call in send.await_args_list] == [
        f"{person}@example.com" for person in audience
    ]
    assert all("tracking-1" in call.args[2] for call in send.await_args_list)
    asyncio.run(email_service.notify_order("order-1", status))
    assert send.await_count == len(audience)


def test_support_notification_uses_customer_reply_to(monkeypatch):
    _configure(monkeypatch)
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(email_service, "send_email", send)
    assert asyncio.run(email_service.notify_support({
        "name": "Customer", "email": "customer@example.com", "subject": "Help", "message": "Question",
    }, "message-1"))
    assert send.await_args.args[0] == "admin@example.com"
    assert send.await_args.kwargs["reply_to"] == "customer@example.com"


def test_failed_order_email_can_retry_without_resending_successful_recipient(monkeypatch):
    _configure(monkeypatch)
    order = {
        "_id": "order-1", "orderId": "print-1", "email": "customer@example.com",
        "email_notifications": {},
    }

    async def update(query, changes):
        for key, value in changes["$set"].items():
            collection, marker = key.split(".", 1)
            if collection == "email_notification_payloads":
                order.setdefault(collection, {}).setdefault(marker, value)
            else:
                order.setdefault(collection, {})[marker] = value

    monkeypatch.setattr(email_service, "db", SimpleNamespace(print_orders=SimpleNamespace(
        find_one=AsyncMock(return_value=order), update_one=update,
    )))
    send = AsyncMock(side_effect=[True, False, True])
    monkeypatch.setattr(email_service, "send_email", send)
    asyncio.run(email_service.notify_order("order-1", "FAILED"))
    assert order["email_notifications"] == {"issue_customer": True}
    asyncio.run(email_service.notify_order("order-1", "FAILED"))
    assert [call.args[0] for call in send.await_args_list] == [
        "customer@example.com", "admin@example.com", "admin@example.com",
    ]
    assert send.await_args_list[1].kwargs["idempotency_key"] == send.await_args_list[2].kwargs["idempotency_key"]
    assert order["email_notifications"] == {"issue_customer": True, "issue_admin": True}


def test_order_retry_keeps_payload_immutable_as_status_tracking_and_sender_change(monkeypatch):
    _configure(monkeypatch)
    order = {
        "_id": "order-1", "orderId": "print-1", "email": "customer@example.com",
        "trackingInfo": {"tracking_number": "original-tracking"},
    }

    async def update(query, changes):
        for key, value in changes["$set"].items():
            collection, marker = key.split(".", 1)
            if collection == "email_notification_payloads":
                order.setdefault(collection, {}).setdefault(marker, value)
            else:
                order.setdefault(collection, {})[marker] = value

    monkeypatch.setattr(email_service, "db", SimpleNamespace(print_orders=SimpleNamespace(
        find_one=AsyncMock(return_value=order), update_one=update,
    )))
    sent = []

    async def send(*args, **kwargs):
        assert "shipped_customer" in order["email_notification_payloads"]
        sent.append((args, kwargs))
        return len(sent) > 1

    monkeypatch.setattr(email_service, "send_email", send)
    asyncio.run(email_service.notify_order("order-1", "SHIPPED"))
    order["trackingInfo"]["tracking_number"] = "new-tracking"
    order["email"] = "new-customer@example.com"
    monkeypatch.setenv("RESEND_FROM_EMAIL", "new-sender@example.com")
    asyncio.run(email_service.notify_order("order-1", "IN_TRANSIT"))
    assert sent[0] == sent[1]
    assert "original-tracking" in sent[1][0][2]
    assert order["email_notifications"]["shipped_customer"] is True


def test_order_does_not_send_before_notification_payload_is_persisted(monkeypatch):
    _configure(monkeypatch)
    order = {"_id": "order-1", "orderId": "print-1", "email": "customer@example.com"}
    update = AsyncMock(side_effect=RuntimeError("database unavailable"))
    monkeypatch.setattr(email_service, "db", SimpleNamespace(print_orders=SimpleNamespace(
        find_one=AsyncMock(return_value=order), update_one=update,
    )))
    send = AsyncMock()
    monkeypatch.setattr(email_service, "send_email", send)
    asyncio.run(email_service.notify_order("order-1", "SHIPPED"))
    send.assert_not_called()
    assert update.await_args.args[0] == {
        "_id": "order-1", "email_notification_payloads.shipped_customer": {"$exists": False},
    }


def test_paid_notification_retries_only_failed_recipient_with_immutable_payload(monkeypatch):
    from bson import ObjectId
    _configure(monkeypatch)
    order = {
        "_id": ObjectId(), "user_id": str(ObjectId()), "storybook_title": "Original title", "amount": 42.5,
    }
    user = {"email": "customer@example.com"}

    async def update(query, changes):
        for key, value in changes["$set"].items():
            collection, marker = key.split(".", 1)
            if collection == "email_notification_payloads":
                order.setdefault(collection, {}).setdefault(marker, value)
            else:
                order.setdefault(collection, {})[marker] = value

    database = SimpleNamespace(
        orders=SimpleNamespace(find_one=AsyncMock(return_value=order), update_one=update),
        users=SimpleNamespace(find_one=AsyncMock(return_value=user)),
    )
    send = AsyncMock(side_effect=[False, True, True])
    monkeypatch.setattr(email_service, "send_email", send)
    asyncio.run(email_service.notify_paid(order, database))
    assert order["email_notifications"] == {"paid_admin": True}
    assert "Original title" in send.await_args_list[0].args[2]
    assert "42.50" in send.await_args_list[0].args[2]
    order["storybook_title"] = "Changed title"
    order["amount"] = 50
    user["email"] = "changed@example.com"
    monkeypatch.setenv("RESEND_FROM_EMAIL", "changed-sender@example.com")
    asyncio.run(email_service.notify_paid(order, database))
    assert send.await_args_list[0] == send.await_args_list[2]
    assert send.await_args_list[0].kwargs["idempotency_key"].startswith("payment-")
    assert order["email_notifications"] == {"paid_admin": True, "paid_customer": True}
    asyncio.run(email_service.notify_paid(order, database))
    assert send.await_count == 3


def test_email_configuration_aliases_and_canonical_precedence(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.delenv("RESEND_FROM_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_NOTIFICATION_EMAIL", raising=False)
    monkeypatch.setenv("SMTP_FROM_EMAIL", "legacy-sender@example.com")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "legacy-admin@example.com")
    assert email_service.is_configured()
    assert email_service.sender_email() == "legacy-sender@example.com"
    assert email_service.admin_email() == "legacy-admin@example.com"
    monkeypatch.setenv("RESEND_FROM_EMAIL", "canonical-sender@example.com")
    monkeypatch.setenv("ADMIN_NOTIFICATION_EMAIL", "canonical-admin@example.com")
    assert email_service.sender_email() == "canonical-sender@example.com"
    assert email_service.admin_email() == "canonical-admin@example.com"
