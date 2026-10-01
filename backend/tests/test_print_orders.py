import pytest
import re
import asyncio
from fastapi import HTTPException

from models import ShippingAddress
import print_orders
from models import CreatePrintOrderInput
from pdf_service import build_print_cover_pdf, build_print_interior_pdf, pdf_md5sum
from print_orders import calculate_costs, validate_shipping_address
from pricing import public_pricing
from printful_service import PrintfulRejected, PrintfulService


def _pdf_page_count(pdf_bytes: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b", pdf_bytes))


def test_calculate_costs_supported_page_counts():
    costs = calculate_costs(10, 2)
    assert costs["base_price"] == 13.0
    assert costs["shipping_price"] == 7.6
    assert costs["provider_total"] == 20.6
    assert costs["retail_unit_price"] == 30.99
    assert costs["retail_margin"] == 10.39
    assert costs["retail_total"] == 61.98


def test_calculate_costs_rejects_invalid_page_count():
    with pytest.raises(ValueError):
        calculate_costs(7, 1)


def test_printful_does_not_retry_a_definitive_rejection(monkeypatch):
    monkeypatch.setenv("PRINTFUL_API_KEY", "test-token")
    calls = []

    def reject(*_args, **_kwargs):
        calls.append(1)
        return type("Response", (), {"status_code": 400, "text": "Invalid address"})()

    monkeypatch.setattr("printful_service.requests.request", reject)
    with pytest.raises(PrintfulRejected) as exc:
        PrintfulService().create_order({})
    assert exc.value.status_code == 400
    assert len(calls) == 1


def test_public_pricing_surfaces_print_price_only():
    payload = public_pricing()
    tiers = {tier["id"]: tier for tier in payload["tiers"]}

    assert payload["print_shipping_price"] == 7.6
    assert tiers["blessing_5"]["price"] == 25.99
    assert "download_price" not in tiers["blessing_5"]
    assert tiers["storybook_10"]["price"] == 30.99
    assert "One printed copy with standard shipping" in tiers["storybook_10"]["features"]


def test_validate_shipping_address_requires_us_state():
    address = ShippingAddress(
        name="John Doe",
        street1="123 Main St",
        city="Charlotte",
        state_code="",
        country_code="US",
        postcode="28202",
    )
    with pytest.raises(ValueError):
        validate_shipping_address(address)


def test_pdf_generation_for_print_formats():
    book = {
        "title": "Sample Book",
        "subtitle": "Subtitle",
        "cover_image": "",
        "pages": [{"page_number": 1, "text": "Page 1 text"}, {"page_number": 2, "text": "Page 2 text"}],
        "closing_blessing": "Blessing",
    }
    interior = build_print_interior_pdf(book, 5)
    cover = build_print_cover_pdf(book)
    assert interior.startswith(b"%PDF")
    assert cover.startswith(b"%PDF")
    assert _pdf_page_count(interior) == 5
    assert _pdf_page_count(cover) == 1
    assert len(pdf_md5sum(interior)) == 32
    assert len(pdf_md5sum(cover)) == 32


def test_parse_printful_webhook_event():
    payload = {
        "type": "shipment_sent",
        "data": {
            "order": {
                "id": "po_123",
                "external_id": "print-abc",
                "status": "fulfilled",
            },
            "shipment": {
                "tracking_number": "1Z123",
                "tracking_url": "https://tracking.example/1Z123",
                "carrier": "UPS",
                "status": "shipped",
            },
        },
    }
    event = PrintfulService.parse_status_event(payload)
    assert event is not None
    assert event["order_id"] == "po_123"
    assert event["external_id"] == "print-abc"
    assert event["status"] == "fulfilled"
    assert event["tracking_info"]["tracking_number"] == "1Z123"


def test_parse_printful_webhook_event_alternate_payload_shapes():
    payload = {
        "event": "order_updated",
        "result": {
            "id": "po_456",
            "external_id": "print-def",
            "status": "delivered",
            "shipments": [{"carrier": "UPS"}],
        },
    }
    event = PrintfulService.parse_status_event(payload)
    assert event is not None
    assert event["event_type"] == "order_updated"
    assert event["order_id"] == "po_456"
    assert event["external_id"] == "print-def"
    assert event["status"] == "delivered"
    assert event["tracking_info"]["carrier"] == "UPS"


def test_parse_printful_webhook_event_top_level_event_key():
    payload = {
        "event": "order_created",
        "id": "po_789",
        "external_id": "print-ghi",
        "status": "pending",
        "tracking_info": {"tracking_number": "TRACK-1"},
    }
    event = PrintfulService.parse_status_event(payload)
    assert event is not None
    assert event["order_id"] == "po_789"
    assert event["external_id"] == "print-ghi"
    assert event["status"] == "pending"
    assert event["tracking_info"]["tracking_number"] == "TRACK-1"


def test_parse_printful_webhook_event_requires_event_type():
    payload = {"id": "po_999", "status": "pending"}
    assert PrintfulService.parse_status_event(payload) is None


def test_parse_printful_order_state_handles_nested_order_payload():
    payload = {
        "order": {
            "id": "po_654",
            "external_id": "print-jkl",
            "status": "inprocess",
        },
        "shipments": [{"carrier": "USPS", "tracking_number": "TRACK-2"}],
    }
    event = PrintfulService.parse_order_state(payload)
    assert event is not None
    assert event["order_id"] == "po_654"
    assert event["external_id"] == "print-jkl"
    assert event["status"] == "inprocess"
    assert event["tracking_info"]["tracking_number"] == "TRACK-2"


def test_map_shipping_level_supports_express():
    assert print_orders._map_shipping_level("EXPRESS") == "EXPRESS"
    assert print_orders._map_shipping_level("priority") == "EXPRESS"


@pytest.mark.parametrize("failure, releases", [
    (RuntimeError("timeout"), False),
    (PrintfulRejected(400, "Invalid address"), True),
])
def test_create_print_order_handles_printful_failure(monkeypatch, failure, releases):
    monkeypatch.setenv("PRINTFUL_API_KEY", "test-token")
    monkeypatch.setenv("PRINTFUL_PRODUCT_ID", "product-1")
    monkeypatch.setenv("PRINTFUL_VARIANT_ID", "100")

    updates = []

    class _Storybooks:
        async def find_one(self, _query):
            return {"_id": "507f1f77bcf86cd799439011", "user_id": "u-1", "page_count": 5, "pages": [], "status": "ready", "is_paid": True}

        async def update_one(self, _query, update):
            updates.append(update)
            return type("Result", (), {"modified_count": 1})()

    class _PrintOrders:
        async def insert_one(self, _doc):
            raise AssertionError("insert_one should not be called when Printify creation fails")

    class _DB:
        storybooks = _Storybooks()
        print_orders = _PrintOrders()

    class _UUID:
        hex = "abc123abc123abc123abc123abc123ab"

    scrubbed = []

    def _scrub(path):
        scrubbed.append(path)

    monkeypatch.setattr(print_orders, "db", _DB())
    monkeypatch.setattr(print_orders.uuid, "uuid4", lambda: _UUID())
    monkeypatch.setattr(print_orders, "build_print_interior_pdf", lambda *_a, **_k: b"%PDF interior")
    monkeypatch.setattr(print_orders, "build_print_cover_pdf", lambda *_a, **_k: b"%PDF cover")
    monkeypatch.setattr(print_orders, "put_object", lambda path, *_a, **_k: {"url": f"https://example.com/{path}"})
    monkeypatch.setattr(print_orders, "scrub_object", _scrub)
    def _raise_printify(*_a, **_k):
        raise failure

    monkeypatch.setattr(print_orders.printful_service, "create_order", _raise_printify)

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
    assert exc.value.status_code == 502
    assert bool(scrubbed) is releases
    assert any("$unset" in update for update in updates) is releases
    assert "contact support" in exc.value.detail


def test_create_print_order_builds_printful_payload_and_persists_order_id(monkeypatch):
    monkeypatch.setenv("PRINTFUL_API_KEY", "test-token")
    monkeypatch.setenv("PRINTFUL_PRODUCT_ID", "product-1")
    monkeypatch.setenv("PRINTFUL_VARIANT_ID", "100")

    inserted_docs = []
    captured_payloads = []

    class _Storybooks:
        placed = False

        async def find_one(self, _query):
            return {"_id": "507f1f77bcf86cd799439011", "user_id": "u-1", "page_count": 5, "pages": [], "status": "ready", "is_paid": True}

        async def update_one(self, _query, update):
            if "$set" in update:
                if self.placed:
                    return type("Result", (), {"modified_count": 0})()
                self.placed = True
            return type("Result", (), {"modified_count": 1})()

    class _InsertResult:
        inserted_id = "507f1f77bcf86cd799439099"

    class _PrintOrders:
        async def insert_one(self, doc):
            inserted_docs.append(doc)
            return _InsertResult()

    class _DB:
        storybooks = _Storybooks()
        print_orders = _PrintOrders()

    class _UUID:
        hex = "abc123abc123abc123abc123abc123ab"

    monkeypatch.setattr(print_orders, "db", _DB())
    monkeypatch.setattr(print_orders.uuid, "uuid4", lambda: _UUID())
    monkeypatch.setattr(print_orders, "build_print_interior_pdf", lambda *_a, **_k: b"%PDF interior")
    monkeypatch.setattr(print_orders, "build_print_cover_pdf", lambda *_a, **_k: b"%PDF cover")
    monkeypatch.setattr(print_orders, "put_object", lambda path, *_a, **_k: {"url": f"https://example.com/{path}"})
    monkeypatch.setattr(print_orders, "scrub_object", lambda *_a: None)
    def _capture(payload):
        captured_payloads.append(payload)
        return {"id": "po_123", "status": "pending"}

    monkeypatch.setattr(print_orders.printful_service, "create_order", _capture)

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
        shipping_level="MAIL",
    )

    extra_copy = body.model_copy(update={"quantity": 2})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(extra_copy, current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 422
    assert not captured_payloads

    response = asyncio.run(print_orders.create_print_order(body, current={"_id": "u-1", "email": "jane@example.com"}))

    assert response["printfulOrderId"] == "po_123"
    assert inserted_docs
    assert inserted_docs[0]["printfulOrderId"] == "po_123"
    assert captured_payloads[0]["shipping"] == "STANDARD"
    assert captured_payloads[0]["recipient"]["name"] == "Jane Doe"
    assert captured_payloads[0]["items"][0]["quantity"] == 1
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(body, current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 409
    assert len(captured_payloads) == 1
    assert captured_payloads[0]["items"][0]["sync_variant_id"] == 100
    files = captured_payloads[0]["items"][0]["files"]
    assert files[0]["type"] == "cover"
    assert files[0]["url"].endswith("/print-orders/print-abc123abc123ab/cover.pdf")
    assert files[1]["type"] == "interior"
    assert files[1]["url"].endswith("/print-orders/print-abc123abc123ab/interior.pdf")


def test_printful_webhook_returns_404_when_order_missing(monkeypatch):
    monkeypatch.setenv("PRINTFUL_WEBHOOK_SECRET", "secret-1")

    class _Result:
        matched_count = 0

    class _PrintOrders:
        async def update_one(self, _query, _update):
            return _Result()

    class _DB:
        print_orders = _PrintOrders()

    monkeypatch.setattr(print_orders, "db", _DB())

    class _Request:
        headers = {"x-printful-webhook-secret": "secret-1"}

        async def json(self):
            return {"type": "order_updated", "data": {"id": "po_123", "status": "shipped"}}

    request = _Request()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.printful_webhook(request))

    assert exc.value.status_code == 404


def test_printify_webhook_alias_returns_gone():
    class _Request:
        headers = {}

    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.printify_webhook_alias(_Request()))

    assert exc.value.status_code == 410
