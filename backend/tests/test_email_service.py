import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import email_service
import server
from bson import ObjectId
from models import ContactInput


@pytest.fixture(autouse=True)
def email_environment(monkeypatch):
    monkeypatch.delenv("RESEND_FROM_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_NOTIFICATION_EMAIL", raising=False)
    monkeypatch.setenv("SMTP_FROM_EMAIL", "sender@example.com")


def capture_emails(monkeypatch, calls):
    def post(_url, **kwargs):
        calls.append(kwargs["json"])
        return SimpleNamespace(status_code=200)
    monkeypatch.setattr(email_service.requests, "post", post)


def order_database(monkeypatch, order):
    class Orders:
        async def find_one(self, query):
            assert query == {"_id": order["_id"]}
            return order

        async def update_one(self, query, update):
            for key, value in update["$set"].items():
                collection, marker = key.split(".", 1)
                target = order.setdefault(collection, {})
                if key in query and marker in target:
                    continue
                target[marker] = value

    orders = Orders()
    database = SimpleNamespace(
        print_orders=orders, orders=orders,
        users=SimpleNamespace(find_one=AsyncMock(return_value={"email": order["email"]})),
    )
    monkeypatch.setattr(email_service, "db", database)
    return database


def test_send_email_skips_when_resend_is_not_configured(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)

    assert asyncio.run(email_service.send_email("customer@example.com", "Hello", "<p>Hello</p>")) is False


def test_contact_notification_uses_configured_addresses_and_plain_text_content(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "sender@example.com")
    capture_emails(monkeypatch, calls)

    assert asyncio.run(email_service.notify_support({
        "name": "<Alice>", "email": "alice@example.com", "subject": "Help\r\nplease", "message": "<script>",
    }, "message-1")) is True
    assert calls[0]["from"] == "sender@example.com"
    assert calls[0]["to"] == ["admin@example.com"]
    assert calls[0]["reply_to"] == "alice@example.com"
    assert "<Alice>" in calls[0]["text"]
    assert "<script>" in calls[0]["text"]
    assert "html" not in calls[0]
    assert "\r" not in calls[0]["subject"] and "\n" not in calls[0]["subject"]


def test_contact_submission_triggers_admin_notification(monkeypatch):
    saved = []

    class ContactMessages:
        async def count_documents(self, _query):
            return 0

        async def insert_one(self, message):
            saved.append(message)
            return SimpleNamespace(inserted_id=ObjectId())

    class Request:
        headers = {}
        client = SimpleNamespace(host="127.0.0.1")

    monkeypatch.setattr(server, "db", SimpleNamespace(contact_messages=ContactMessages()))
    notify = AsyncMock(return_value=True)
    monkeypatch.setattr(email_service, "notify_support", notify)
    body = ContactInput(name="Jane", email="jane@example.com", subject="Help", message="Please help me.")

    response = asyncio.run(server.contact(body, Request()))

    assert response["ok"] is True
    assert len(saved) == 1
    assert notify.await_count == 1
    assert notify.await_args.args[0]["name"] == "Jane"
    assert notify.await_args.args[0]["email"] == "jane@example.com"
    assert notify.await_args.args[1] == response["id"]


def test_order_email_recipients_and_untrusted_tracking_url(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    capture_emails(monkeypatch, calls)

    order = {
        "_id": "order-1", "user_id": str(ObjectId()), "email": "customer@example.com",
        "storybook_title": "A book", "amount": 42.5,
        "trackingInfo": {"tracking_url": "javascript:alert(1)", "tracking_number": "123"},
    }
    database = order_database(monkeypatch, order)
    asyncio.run(email_service.notify_paid(order, database))
    asyncio.run(email_service.notify_order("order-1", "SHIPPED"))
    assert [call["to"] for call in calls] == [
        ["customer@example.com"], ["admin@example.com"], ["customer@example.com"],
    ]
    assert "javascript:" not in calls[2]["text"]
    assert "Tracking number: 123" in calls[2]["text"]
    assert all("html" not in call for call in calls)
    assert "A book" in calls[0]["text"]
    assert "42.50" in calls[0]["text"]


def test_order_issue_email_notifies_admin_and_customer(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    capture_emails(monkeypatch, calls)

    order_database(monkeypatch, {"_id": "order-1", "email": "customer@example.com"})
    asyncio.run(email_service.notify_order("order-1", "FAILED"))
    assert [call["to"] for call in calls] == [["customer@example.com"], ["admin@example.com"]]
    assert all("FAILED" in call["text"] and "html" not in call for call in calls)


def test_order_email_does_not_duplicate_an_admin_customer_address(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    capture_emails(monkeypatch, calls)
    order_database(monkeypatch, {"_id": "order-1", "email": "admin@example.com"})
    asyncio.run(email_service.notify_order("order-1", "FAILED"))
    asyncio.run(email_service.notify_order("order-1", "FAILED"))
    assert [call["to"] for call in calls] == [["admin@example.com"]]
