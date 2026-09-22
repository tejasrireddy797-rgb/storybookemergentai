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


def test_print_order_requires_printful_configuration(monkeypatch):
    monkeypatch.delenv("PRINTFUL_API_KEY", raising=False)
    monkeypatch.delenv("PRINTFUL_PRODUCT_ID", raising=False)
    monkeypatch.delenv("PRINTFUL_VARIANT_ID", raising=False)
    with pytest.raises(HTTPException) as exc:
        print_orders._require_printful_configured()
    assert exc.value.status_code == 503


def test_create_print_order_requires_paid_storybook(monkeypatch):
    monkeypatch.setenv("PRINTFUL_API_KEY", "test-token")
    monkeypatch.setenv("PRINTFUL_PRODUCT_ID", "product-1")
    monkeypatch.setenv("PRINTFUL_VARIANT_ID", "100")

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
        "printful_order_id": "pf-1",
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
        "printfulOrderId": "pf-2",
        "status": "CREATED",
        "trackingInfo": {},
    }
    out = print_orders._serialize(raw)
    assert out["id"] == "507f1f77bcf86cd799439012"
    assert out["orderId"] == "print-456"
    assert out["customerId"] == "u-2"


def test_list_print_orders_filters_by_storybook(monkeypatch):
    captured = {}

    class _Cursor:
        def sort(self, *_args, **_kwargs):
            return self

        def __aiter__(self):
            async def _iterate():
                if False:
                    yield None
            return _iterate()

    class _PrintOrders:
        def find(self, query):
            captured["query"] = query
            return _Cursor()

    class _DB:
        print_orders = _PrintOrders()

    monkeypatch.setattr(print_orders, "db", _DB())

    items = asyncio.run(
        print_orders.list_print_orders(
            storybook_id="book-1",
            current={"_id": "u-1"},
        )
    )

    assert items == []
    assert captured["query"] == {
        "$and": [
            {"$or": [{"customerId": "u-1"}, {"customer_id": "u-1"}]},
            {"$or": [{"storybookId": "book-1"}, {"storybook_id": "book-1"}]},
        ]
    }
