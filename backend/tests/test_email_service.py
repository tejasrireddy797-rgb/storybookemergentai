import asyncio
import sys
from types import SimpleNamespace

import email_service
import server
from bson import ObjectId
from models import ContactInput


def test_send_email_skips_when_resend_is_not_configured(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)

    assert email_service.send_email("customer@example.com", "Hello", "<p>Hello</p>") is False


def test_contact_notification_uses_configured_addresses_and_escapes_content(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "sender@example.com")
    monkeypatch.setitem(sys.modules, "resend", SimpleNamespace(
        Emails=SimpleNamespace(send=lambda payload: calls.append(payload)),
    ))

    assert email_service.send_contact_notification("<Alice>", "alice@example.com", "Help", "<script>") is True
    assert calls[0]["from"] == "sender@example.com"
    assert calls[0]["to"] == ["admin@example.com"]
    assert "&lt;Alice&gt;" in calls[0]["html"]
    assert "&lt;script&gt;" in calls[0]["html"]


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

    notified = []
    monkeypatch.setattr(server, "db", SimpleNamespace(contact_messages=ContactMessages()))
    monkeypatch.setattr(server, "send_contact_notification", lambda *args: notified.append(args))
    body = ContactInput(name="Jane", email="jane@example.com", subject="Help", message="Please help me.")

    response = asyncio.run(server.contact(body, Request()))

    assert response["ok"] is True
    assert len(saved) == 1
    assert notified == [("Jane", "jane@example.com", "Help", "Please help me.")]


def test_order_email_recipients_and_untrusted_tracking_url(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    monkeypatch.setitem(sys.modules, "resend", SimpleNamespace(
        Emails=SimpleNamespace(send=lambda payload: calls.append(payload)),
    ))

    email_service.send_order_confirmation("customer@example.com", "order-1", "A book")
    email_service.send_shipment_notification(
        "customer@example.com", "order-1", {"tracking_url": "javascript:alert(1)", "tracking_number": "123"},
    )
    assert [call["to"] for call in calls] == [
        ["admin@example.com"], ["customer@example.com"], ["customer@example.com"],
    ]
    assert "javascript:" not in calls[2]["html"]
    assert "Tracking number: 123" in calls[2]["html"]


def test_order_issue_email_notifies_admin_and_customer(monkeypatch):
    calls = []
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("ADMIN_EMAIL_FOR_NOTIFICATIONS", "admin@example.com")
    monkeypatch.setitem(sys.modules, "resend", SimpleNamespace(
        Emails=SimpleNamespace(send=lambda payload: calls.append(payload)),
    ))

    assert email_service.send_order_issue_notification("customer@example.com", "order-1", "Failed") is True
    assert [call["to"] for call in calls] == [["admin@example.com"], ["customer@example.com"]]
