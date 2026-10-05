import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from bson import ObjectId
from dotenv import dotenv_values
from fastapi import HTTPException

import print_orders
from models import CheckoutPayload
from rpiprint_service import RpiPrintRejected, load_product_spec
from test_print_orders import (
    _body, _book, _media_box, _patch_flow, _pdf_page_count,
    _WebhookRequest, _webhook_db,
)
from pdf_service import build_print_cover_pdf, build_print_interior_pdf


def test_confirmed_8x8_template_builds_correct_print_files(monkeypatch):
    config = dotenv_values(Path(__file__).parents[1] / ".env.example")
    for name, value in config.items():
        if name.startswith("RPI_PRINT_") and value:
            monkeypatch.setenv(name, value)
    spec = load_product_spec()
    assert spec.sku == "BKPH_HCIW_STD_8.000x8.000IN_80C_MT_40_100T_GLS_44"
    assert spec.page_count == 20
    assert spec.panel_width == pytest.approx(8 * 72)
    assert spec.spine_width == pytest.approx(0.063 * 72)
    interior = build_print_interior_pdf(_book(), spec)
    cover = build_print_cover_pdf(_book(), spec)
    assert _pdf_page_count(interior) == 20
    assert _pdf_page_count(cover) == 1
    assert _media_box(interior) == pytest.approx([0, 0, 8.25 * 72, 8.25 * 72])
    assert _media_box(cover) == pytest.approx([0, 0, 16.313 * 72, 8.25 * 72])


@pytest.mark.parametrize("payload", [[], "not an object", None])
def test_webhook_rejects_non_object_payload(monkeypatch, payload):
    updates = _webhook_db(monkeypatch)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest(payload)))
    assert exc.value.status_code == 400
    assert not updates


def test_webhook_rejects_malformed_json(monkeypatch):
    _webhook_db(monkeypatch)
    request = _WebhookRequest({})
    request.json = AsyncMock(side_effect=ValueError("invalid JSON"))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.rpiprint_webhook(request))
    assert exc.value.status_code == 400


def test_webhook_fails_closed_without_configured_secret(monkeypatch):
    monkeypatch.delenv("RPI_PRINT_WEBHOOK_SECRET", raising=False)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest({}, token=None)))
    assert exc.value.status_code == 503


def test_webhook_rejects_non_ascii_invalid_token(monkeypatch):
    _webhook_db(monkeypatch)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest({}, token="invalid-☃")))
    assert exc.value.status_code == 401


def test_webhook_notifies_only_after_persisting_status(monkeypatch):
    updates = _webhook_db(monkeypatch)
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "noreply@example.com")
    print_orders.db.print_orders.find_one = AsyncMock(return_value={"_id": "order-1"})

    async def notify(order_id, status):
        assert updates[0][1]["$set"]["status"] == "SHIPPED"
        assert order_id == "order-1" and status == "SHIPPED"

    sender = AsyncMock(side_effect=notify)
    monkeypatch.setattr(print_orders, "notify_order", sender)
    assert asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest({
        "customerOrderId": "print-1", "status": "SHIPPED",
        "trackingNumber": "tracking-1",
    }))) == {"ok": True}
    sender.assert_awaited_once()
    assert updates[0][1]["$set"]["trackingInfo"]["tracking_number"] == "tracking-1"


@pytest.mark.parametrize("transaction", [None, {"payment_status": "paid"}])
def test_checkout_checks_payment_ownership_before_submission(monkeypatch, transaction):
    lookup = AsyncMock(return_value=transaction)
    submit = AsyncMock(return_value={"orderId": "print-123"})
    monkeypatch.setattr(print_orders, "db", SimpleNamespace(
        payment_transactions=SimpleNamespace(find_one=lookup),
    ))
    monkeypatch.setattr(print_orders, "create_print_order", submit)
    body = CheckoutPayload(**_body().model_dump(), stripe_payment_id="pi_test")
    if transaction is None:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(print_orders.checkout_and_submit_to_print(body, current={"_id": "u-1"}))
        assert exc.value.status_code == 402
        submit.assert_not_called()
    else:
        assert asyncio.run(print_orders.checkout_and_submit_to_print(
            body, current={"_id": "u-1"},
        )) == {"orderId": "print-123"}
    lookup.assert_awaited_once_with({
        "stripe_payment_intent_id": "pi_test", "user_id": "u-1",
        "storybook_id": body.storybook_id, "payment_status": "paid",
    })


def test_checkout_reuses_paid_print_flow_and_notifies(monkeypatch):
    fake, _, _ = _patch_flow(monkeypatch, _book(), lambda payload: {"status": "RECEIVED"})
    notify = AsyncMock()
    monkeypatch.setattr(print_orders, "notify_order", notify)
    result = asyncio.run(print_orders.checkout_and_submit_to_print(
        CheckoutPayload(**_body().model_dump()), current={"_id": "u-1"},
    ))
    assert result["status"] == "RECEIVED"
    notify.assert_awaited_once_with(ObjectId(result["id"]), "RECEIVED")


def test_paid_order_retains_price_after_admin_price_change(monkeypatch):
    book = _book(order_id="507f1f77bcf86cd799439022")
    payloads = []
    fake, _, _ = _patch_flow(monkeypatch, book, lambda payload: payloads.append(payload) or {})
    lookup = AsyncMock(return_value={"amount": 42.50})
    fake.orders = SimpleNamespace(find_one=lookup)
    result = asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1"}))
    assert result["costs"]["retail_total"] == 42.50
    assert payloads[0]["orderItems"][0]["retailPrice"] == "42.50"


def test_definitive_rejection_notifies_then_releases_claim(monkeypatch):
    def reject(payload):
        raise RpiPrintRejected(400, "Invalid address")

    fake, _, _ = _patch_flow(monkeypatch, _book(), reject)

    async def notify(order_id, status):
        assert not fake.deleted
        assert fake.placed
        assert status == "REJECTED"

    sender = AsyncMock(side_effect=notify)
    monkeypatch.setattr(print_orders, "notify_order", sender)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1"}))
    assert exc.value.status_code == 502
    sender.assert_awaited_once()
    assert fake.deleted and not fake.placed
