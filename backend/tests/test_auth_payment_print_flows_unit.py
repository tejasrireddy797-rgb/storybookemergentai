import asyncio

import pytest
from bson import ObjectId
from fastapi import HTTPException

import admin
import print_orders
from models import CreatePrintOrderInput, ShippingAddress


def test_require_admin_allows_role_and_claim_flags():
    assert asyncio.run(admin.require_admin(current={"_id": "1", "role": "admin"}))["role"] == "admin"
    assert asyncio.run(admin.require_admin(current={"_id": "1", "is_admin": True}))["is_admin"] is True
    with pytest.raises(HTTPException) as exc:
        asyncio.run(admin.require_admin(current={"_id": "1", "role": "user"}))
    assert exc.value.status_code == 403


def test_print_order_requires_printify_configuration(monkeypatch):
    monkeypatch.delenv("PRINTIFY_API_TOKEN", raising=False)
    monkeypatch.delenv("PRINTIFY_SHOP_ID", raising=False)
    monkeypatch.delenv("PRINTIFY_PRODUCT_ID", raising=False)
    monkeypatch.delenv("PRINTIFY_VARIANT_ID", raising=False)
    with pytest.raises(HTTPException) as exc:
        print_orders._require_printify_configured()
    assert exc.value.status_code == 503


def test_create_print_order_requires_paid_storybook(monkeypatch):
    monkeypatch.setenv("PRINTIFY_API_TOKEN", "test-token")
    monkeypatch.setenv("PRINTIFY_SHOP_ID", "shop-1")
    monkeypatch.setenv("PRINTIFY_PRODUCT_ID", "product-1")
    monkeypatch.setenv("PRINTIFY_VARIANT_ID", "100")

    class _Storybooks:
        async def find_one(self, _query):
            return {
                "_id": ObjectId("507f1f77bcf86cd799439011"),
                "user_id": "u-1",
                "status": "ready",
                "is_paid": False,
                "page_count": 5,
                "pages": [],
            }

    class _DB:
        storybooks = _Storybooks()

    monkeypatch.setattr(print_orders, "db", _DB())

    body = CreatePrintOrderInput(
        storybook_id="507f1f77bcf86cd799439011",
        page_count=5,
        quantity=1,
        shipping_address=ShippingAddress(
            name="Jane Doe",
            street1="123 Main",
            city="Charlotte",
            state_code="NC",
            country_code="US",
            postcode="28202",
        ),
        contact_email="jane@example.com",
    )
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(body, current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 402


def test_serialize_print_order_handles_snake_case_docs():
    raw = {
        "_id": ObjectId("507f1f77bcf86cd799439011"),
        "order_id": "print-123",
        "storybook_id": "book-1",
        "customer_id": "u-1",
        "email": "jane@example.com",
        "shipping_address": {
            "name": "Jane Doe",
            "street1": "123 Main",
            "street2": "",
            "city": "Charlotte",
            "state_code": "NC",
            "country_code": "US",
            "postcode": "28202",
            "phone_number": "",
        },
        "line_items": [],
        "prodigi_job_id": "job-1",
        "status": "CREATED",
        "tracking_info": {},
    }
    out = print_orders._serialize(raw)
    assert out["id"] == "507f1f77bcf86cd799439011"
    assert out["orderId"] == "print-123"
    assert out["customerId"] == "u-1"


def test_serialize_print_order_handles_camel_case_docs():
    raw = {
        "_id": ObjectId("507f1f77bcf86cd799439012"),
        "orderId": "print-456",
        "storybookId": "book-2",
        "customerId": "u-2",
        "email": "john@example.com",
        "shippingAddress": {
            "name": "John Doe",
            "street1": "123 Main",
            "street2": "",
            "city": "Charlotte",
            "state_code": "NC",
            "country_code": "US",
            "postcode": "28202",
            "phone_number": "",
        },
        "lineItems": [],
        "prodigiJobId": "job-2",
        "status": "CREATED",
        "trackingInfo": {},
    }
    out = print_orders._serialize(raw)
    assert out["id"] == "507f1f77bcf86cd799439012"
    assert out["orderId"] == "print-456"
    assert out["customerId"] == "u-2"
