import asyncio
import base64
import io
import re

import pytest
from bson import ObjectId
from fastapi import HTTPException
from PIL import Image
from pydantic import ValidationError

import print_orders
import rpiprint_service
from models import CreatePrintOrderInput, ShippingAddress
from pdf_service import back_cover_message, build_print_cover_pdf, build_print_interior_pdf, pdf_md5sum
from print_orders import calculate_costs, validate_shipping_address
from pricing import public_pricing
from rpiprint_service import RpiConfigError, RpiPrintRejected, RpiPrintService, load_product_spec
from test_preview_lifecycle_unit import Collection

BOOK_ID = "507f1f77bcf86cd799439011"
FRONT_PHOTO_ID = "507f1f77bcf86cd7994390aa"
BACK_PHOTO_ID = "507f1f77bcf86cd7994390bb"

# Illustrative template geometry for tests only (NOT a real RPI SKU spec):
# 8.5in square trim, 0.125in interior bleed, 0.25in spine, 0.75in cover wrap.
RPI_TEST_ENV = {
    "RPI_PRINT_API_KEY": "test-key",
    "RPI_PRINT_SHARED_SECRET": "test-secret",
    "RPI_PRINT_PRODUCT_SKU": "TEST_SKU_20PG",
    "RPI_PRINT_SKU_PAGE_COUNT": "20",
    "RPI_PRINT_INTERIOR_WIDTH_IN": "8.75",
    "RPI_PRINT_INTERIOR_HEIGHT_IN": "8.75",
    "RPI_PRINT_INTERIOR_BLEED_IN": "0.125",
    "RPI_PRINT_COVER_WIDTH_IN": "18.75",
    "RPI_PRINT_COVER_HEIGHT_IN": "10",
    "RPI_PRINT_COVER_BLEED_IN": "0.75",
    "RPI_PRINT_SPINE_WIDTH_IN": "0.25",
}


def _set_rpi_env(monkeypatch, **overrides):
    for name, value in {**RPI_TEST_ENV, **overrides}.items():
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    for name in ("RPI_PRINT_WEBHOOK_URL", "RPI_PRINT_WEBHOOK_SECRET", "RPI_PRINT_SAFE_MARGIN_IN", "RPI_PRINT_SHIPPING_CLASSIFICATION"):
        if name not in overrides:
            monkeypatch.delenv(name, raising=False)


def _pdf_page_count(pdf_bytes: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b", pdf_bytes))


def _media_box(pdf_bytes: bytes) -> list[float]:
    match = re.search(rb"/MediaBox \[\s*([\d.\s]+)\]", pdf_bytes)
    assert match
    return [float(v) for v in match.group(1).split()]


def _jpeg(color: str, size=(40, 30)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="JPEG")
    return out.getvalue()


def _book(page_count=20, **extra):
    return {
        "_id": ObjectId(BOOK_ID),
        "user_id": "u-1",
        "status": "ready",
        "is_paid": True,
        "title": "Grace's Big Day",
        "recipient_name": "Grace",
        "occasion": "Birthday",
        "page_count": page_count,
        "photo_ids": [FRONT_PHOTO_ID, BACK_PHOTO_ID],
        "front_cover_photo_id": FRONT_PHOTO_ID,
        "back_cover_photo_id": BACK_PHOTO_ID,
        "back_cover_message": "Happy 7th birthday, Grace! We love you.",
        "pages": [{"page_number": i + 1, "text": f"Page {i + 1} text.", "image_base64": "data:image/png;base64," + base64.b64encode(_jpeg("white")).decode()} for i in range(page_count)],
        **extra,
    }


def _body(**overrides):
    data = dict(
        storybook_id=BOOK_ID,
        quantity=1,
        approved_for_print=True,
        shipping_address=ShippingAddress(
            name="Jane Doe",
            street1="123 Main",
            city="Charlotte",
            state_code="NC",
            country_code="us",
            postcode="28202",
        ),
        contact_email="jane@example.com",
    )
    data.update(overrides)
    return CreatePrintOrderInput(**data)


# ---------- pricing / validation ----------
def test_calculate_costs_only_supports_the_20_page_storybook():
    costs = calculate_costs(20, 1)
    assert costs == {"retail_unit_price": 35.99, "retail_total": 35.99}
    assert calculate_costs(20, 1, 42.5) == {"retail_unit_price": 42.5, "retail_total": 42.5}
    for pages in (5, 10, 15, 21):
        with pytest.raises(ValueError):
            calculate_costs(pages, 1)


def test_public_pricing_offers_single_storybook():
    payload = public_pricing()
    assert len(payload["tiers"]) == 1
    tier = payload["tiers"][0]
    assert tier["id"] == "storybook"
    assert tier["name"] == "Storybook"
    assert tier["pages"] == 20
    assert tier["price"] == tier["print_price"] == 35.99
    assert payload["addons"] == []
    assert payload["print_shipping_price"] == 7.60
    assert "One printed copy with standard shipping" in tier["features"]


def test_validate_shipping_address_requires_us_state():
    address = ShippingAddress(name="John Doe", street1="123 Main St", city="Charlotte", state_code="", country_code="US", postcode="28202")
    with pytest.raises(ValueError):
        validate_shipping_address(address)


# ---------- product spec configuration ----------
def test_product_spec_loads_validated_geometry(monkeypatch):
    _set_rpi_env(monkeypatch)
    spec = load_product_spec()
    assert spec.sku == "TEST_SKU_20PG"
    assert spec.page_count == 20
    assert spec.interior_size == (8.75 * 72, 8.75 * 72)
    assert spec.panel_width == pytest.approx(8.5 * 72)
    assert spec.panel_height == pytest.approx(8.5 * 72)
    assert spec.front_panel_x == pytest.approx((0.75 + 8.5 + 0.25) * 72)


@pytest.mark.parametrize("overrides, expected", [
    ({"RPI_PRINT_PRODUCT_SKU": None}, "RPI_PRINT_PRODUCT_SKU is required"),
    ({"RPI_PRINT_COVER_WIDTH_IN": None}, "RPI_PRINT_COVER_WIDTH_IN is required"),
    ({"RPI_PRINT_SKU_PAGE_COUNT": "24"}, "RPI_PRINT_SKU_PAGE_COUNT must be 20"),
    ({"RPI_PRINT_SPINE_WIDTH_IN": "abc"}, "RPI_PRINT_SPINE_WIDTH_IN must be a number"),
    ({"RPI_PRINT_COVER_WIDTH_IN": "25"}, "does not match the interior trim"),
])
def test_product_spec_rejects_missing_or_inconsistent_template(monkeypatch, overrides, expected):
    _set_rpi_env(monkeypatch, **overrides)
    with pytest.raises(RpiConfigError) as exc:
        load_product_spec()
    assert any(expected in problem for problem in exc.value.problems)


def test_create_print_order_fails_safely_without_template_spec(monkeypatch):
    _set_rpi_env(monkeypatch, RPI_PRINT_INTERIOR_WIDTH_IN=None)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 503


def test_create_print_order_requires_shared_secret(monkeypatch):
    _set_rpi_env(monkeypatch, RPI_PRINT_SHARED_SECRET=None)
    with pytest.raises(HTTPException) as exc:
        print_orders._require_rpi_configured()
    assert exc.value.status_code == 503


# ---------- PDFs ----------
def test_interior_pdf_has_exactly_20_pages_at_template_size(monkeypatch):
    _set_rpi_env(monkeypatch)
    spec = load_product_spec()
    long_text = " ".join(["word"] * 400)
    book = _book(pages=[{"text": long_text, "image_base64": ""}] * 25)
    interior = build_print_interior_pdf(book, spec)
    assert interior.startswith(b"%PDF")
    assert _pdf_page_count(interior) == 20
    assert _media_box(interior)[2:] == pytest.approx([8.75 * 72, 8.75 * 72])
    assert b"/FontFile2" in interior  # TrueType fonts are embedded for press-ready output
    assert len(pdf_md5sum(interior)) == 32


def test_interior_pdf_pads_short_legacy_books_to_sku_page_count(monkeypatch):
    _set_rpi_env(monkeypatch)
    interior = build_print_interior_pdf(_book(page_count=3), load_product_spec())
    assert _pdf_page_count(interior) == 20


def test_cover_pdf_is_single_wraparound_with_name_and_message(monkeypatch):
    _set_rpi_env(monkeypatch)
    spec = load_product_spec()
    cover = build_print_cover_pdf(_book(), spec, _jpeg("red"), _jpeg("blue"))
    assert _pdf_page_count(cover) == 1
    assert _media_box(cover)[2:] == pytest.approx([18.75 * 72, 10 * 72])
    # Front + back photos are both placed as images.
    assert len(re.findall(rb"/Subtype /Image", cover)) == 2
    assert b"/FontFile2" in cover


def test_cover_text_is_typeset_inside_safe_area(monkeypatch):
    _set_rpi_env(monkeypatch)
    spec = load_product_spec()
    drawn = []
    from reportlab.platypus import Paragraph

    original = Paragraph.drawOn

    def _capture(self, canv, x, y, _sW=0):
        drawn.append((self.getPlainText(), x, y, self.width, self.height))
        return original(self, canv, x, y, _sW)

    monkeypatch.setattr(Paragraph, "drawOn", _capture)
    build_print_cover_pdf(_book(), spec, _jpeg("red"), _jpeg("blue"))
    texts = {text: (x, y, w, h) for text, x, y, w, h in drawn}
    assert "Grace" in texts
    assert "Happy 7th birthday, Grace! We love you." in texts

    x, y, w, h = texts["Grace"]
    front_left = spec.front_panel_x + spec.safe_margin
    front_right = spec.front_panel_x + spec.panel_width - spec.safe_margin
    assert front_left <= x and x + w <= front_right
    assert y >= spec.cover_bleed + spec.safe_margin

    x, y, w, h = texts["Happy 7th birthday, Grace! We love you."]
    back_left = spec.back_panel_x + spec.safe_margin
    back_right = spec.back_panel_x + spec.panel_width - spec.safe_margin
    assert back_left <= x and x + w <= back_right + 0.01
    assert y >= spec.cover_bleed + spec.safe_margin - 0.01


def test_back_cover_message_falls_back_to_blessing_then_occasion():
    assert back_cover_message({"back_cover_message": "  Love  you  "}) == "Love you"
    assert back_cover_message({"closing_blessing": "May joy follow you."}) == "May joy follow you."
    assert back_cover_message({"occasion": "Birthday", "recipient_name": "Grace"}).startswith("Happy Birthday, Grace!")


def test_cover_falls_back_to_generated_illustration_without_photos(monkeypatch):
    _set_rpi_env(monkeypatch)
    cover_image = "data:image/jpeg;base64," + base64.b64encode(_jpeg("green")).decode()
    cover = build_print_cover_pdf(_book(cover_image=cover_image), load_product_spec())
    assert len(re.findall(rb"/Subtype /Image", cover)) >= 1


# ---------- RPI API client ----------
def test_rpi_client_uses_basic_auth_and_orders_create(monkeypatch):
    _set_rpi_env(monkeypatch)
    calls = []

    class _Resp:
        status_code = 201
        content = b'{"customerOrderId": "print-1", "status": "RECEIVED"}'

        def json(self):
            return {"customerOrderId": "print-1", "status": "RECEIVED"}

    def _request(method, url, headers=None, json=None, timeout=None):
        calls.append((method, url, headers, json))
        return _Resp()

    monkeypatch.setattr("rpiprint_service.requests.request", _request)
    result = RpiPrintService().create_order({"customerOrderId": "print-1"})
    assert result["status"] == "RECEIVED"
    method, url, headers, _ = calls[0]
    assert method == "POST"
    assert url == "https://open.api.rpiprint.com/orders/create"
    assert headers["Authorization"] == "Basic " + base64.b64encode(b"test-key:test-secret").decode()


@pytest.mark.parametrize("failure", ["timeout", 503])
def test_rpi_create_order_never_retries(monkeypatch, failure):
    _set_rpi_env(monkeypatch)
    calls = []

    def _request(*_a, **_k):
        calls.append(1)
        if failure == "timeout":
            raise rpiprint_service.requests.Timeout("timed out")
        return type("Resp", (), {"status_code": failure, "text": "unavailable", "content": b""})()

    monkeypatch.setattr("rpiprint_service.requests.request", _request)
    with pytest.raises(Exception):
        RpiPrintService().create_order({})
    assert len(calls) == 1


def test_rpi_rejection_classification():
    assert RpiPrintRejected(400, "Invalid address").definitive is True
    assert RpiPrintRejected(401, "Unauthorized").auth_failure is True
    assert RpiPrintRejected(409, "conflict").definitive is False
    assert RpiPrintRejected(400, "customerOrderId already exists").definitive is False
    assert RpiPrintRejected(502, "bad gateway").definitive is False


def test_parse_rpi_webhook_order_storing_failure():
    event = RpiPrintService.parse_webhook({
        "source": "OrderStoring",
        "data": {"fullOrderId": "StoriesWeWrote/print-abc", "customerOrderId": "print-abc", "message": "Invalid SKU", "isSandbox": True},
    })
    assert event["order_id"] == "print-abc"
    assert event["status"] == "FAILED"
    assert event["message"] == "Invalid SKU"


def test_parse_rpi_order_state_with_tracking():
    state = RpiPrintService.parse_order_state({
        "customerOrderId": "print-abc",
        "status": "shipped",
        "shipments": [{"trackingNumber": "1Z1", "trackingUrl": "https://t.example/1Z1", "carrier": "UPS"}],
    })
    assert state["status"] == "SHIPPED"
    assert state["tracking_info"] == {"tracking_number": "1Z1", "tracking_url": "https://t.example/1Z1", "carrier": "UPS"}


# ---------- create print order flow ----------
class _FakeDB:
    def __init__(self, book):
        outer = self
        self.book = book
        self.storybook_updates = []
        self.order_docs = []
        self.order_updates = []
        self.deleted = []
        self.placed = False

        class _Storybooks:
            async def find_one(self, _query):
                return outer.book

            async def update_one(self, _query, update):
                outer.storybook_updates.append(update)
                if "$set" in update and update["$set"].get("print_order_placed"):
                    if outer.placed:
                        return type("Result", (), {"modified_count": 0})()
                    outer.placed = True
                if "$unset" in update:
                    outer.placed = False
                return type("Result", (), {"modified_count": 1})()

        class _Photos:
            async def find_one(self, query):
                return {"_id": query["_id"], "storage_path": f"photos/{query['_id']}.jpg"}

        class _PrintOrders:
            async def insert_one(self, doc):
                outer.order_docs.append(doc)
                return type("Res", (), {"inserted_id": ObjectId("507f1f77bcf86cd799439099")})()

            async def update_one(self, _query, update):
                outer.order_updates.append(update)
                return type("Res", (), {"matched_count": 1})()

            async def delete_one(self, query):
                outer.deleted.append(query)

        class _Settings:
            doc = None

            async def find_one(self, query):
                assert query == {"_id": "pricing"}
                return self.doc

            async def update_one(self, query, update, upsert=False):
                assert upsert is True
                if self.doc is None:
                    self.doc = {"_id": "pricing", **update["$setOnInsert"]}

        self.storybooks = _Storybooks()
        self.photos = _Photos()
        self.print_orders = _PrintOrders()
        self.settings = _Settings()
        self.app_settings = _Settings()
        self.resource_slots = Collection()


def _patch_flow(monkeypatch, book, create_order):
    _set_rpi_env(monkeypatch, RPI_PRINT_WEBHOOK_URL="https://api.example.com/api/webhooks/rpiprint", RPI_PRINT_WEBHOOK_SECRET="hook-secret")
    fake = _FakeDB(book)
    scrubbed = []
    built = {}

    class _UUID:
        hex = "abc123abc123abc123abc123abc123ab"

    def _cover(book_arg, spec, front, back, output_path=None):
        built["cover"] = (spec.sku, front, back)
        if output_path:
            output_path.write_bytes(b"%PDF cover")
            return b""
        return b"%PDF cover"

    def _interior(book_arg, spec, output_path=None):
        built["interior"] = spec.page_count
        if output_path:
            output_path.write_bytes(b"%PDF interior")
            return b""
        return b"%PDF interior"

    monkeypatch.setattr(print_orders, "db", fake)
    monkeypatch.setattr(print_orders.uuid, "uuid4", lambda: _UUID())
    monkeypatch.setattr(print_orders, "build_print_interior_pdf", _interior)
    monkeypatch.setattr(print_orders, "build_print_cover_pdf", _cover)
    monkeypatch.setattr(print_orders, "get_object", lambda path: (path.encode(), "image/jpeg"))
    monkeypatch.setattr(print_orders, "put_object", lambda path, *_a, **_k: {"url": f"https://cdn.example.com/{path}"})
    monkeypatch.setattr(print_orders, "put_file_object", lambda path, *_a, **_k: {"url": f"https://cdn.example.com/{path}"})
    monkeypatch.setattr(print_orders, "scrub_object", scrubbed.append)
    monkeypatch.setattr(print_orders.rpiprint_service, "create_order", create_order)
    return fake, scrubbed, built


def test_create_print_order_builds_rpi_payload_for_configured_sku(monkeypatch):
    captured = []

    def _create(payload):
        captured.append(payload)
        return {"customerOrderId": payload["customerOrderId"], "status": "RECEIVED"}

    fake, _, built = _patch_flow(monkeypatch, _book(), _create)
    response = asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))

    payload = captured[0]
    assert payload["currency"] == "USD"
    assert payload["shippingClassification"] == "standard"
    assert payload["customerOrderId"] == "print-abc123abc123ab"
    assert payload["webhookUrl"] == "https://api.example.com/api/webhooks/rpiprint?token=hook-secret"
    assert payload["destination"] == {
        "name": "Jane Doe", "address1": "123 Main", "address2": "", "city": "Charlotte", "state": "NC",
        "postal": "28202", "country": "US", "phone": "", "email": "jane@example.com",
    }
    assert len(payload["orderItems"]) == 1
    item = payload["orderItems"][0]
    assert item["sku"] == "TEST_SKU_20PG"
    assert item["quantity"] == 1
    assert item["retailPrice"] == "35.99"
    assert item["itemDescription"] == "Storybook for Grace"
    assert item["product"]["coverUrl"].endswith("/print-orders/print-abc123abc123ab/cover.pdf")
    assert item["product"]["gutsUrl"].endswith("/print-orders/print-abc123abc123ab/interior.pdf")
    assert "imageUrls" not in item and "pages" not in item

    # Covers use the selected front/back photos; interior uses the SKU page count.
    assert built["interior"] == 20
    assert built["cover"] == ("TEST_SKU_20PG", f"photos/{FRONT_PHOTO_ID}.jpg".encode(), f"photos/{BACK_PHOTO_ID}.jpg".encode())

    # Order is persisted before submission and never reported as confirmed on 2xx alone.
    assert fake.order_docs[0]["status"] == "SUBMITTING"
    assert fake.order_docs[0]["provider"] == "rpiprint"
    assert fake.order_docs[0]["approved_for_print"] is True
    assert fake.order_docs[0]["approved_by"] == "u-1"
    assert fake.order_docs[0]["approved_at"]
    assert fake.order_docs[0]["lineItems"][0]["sku"] == "TEST_SKU_20PG"
    assert fake.order_updates[-1]["$set"]["status"] == "RECEIVED"
    assert response["status"] == "RECEIVED"
    assert response["rpiOrderId"] == "print-abc123abc123ab"

    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 409
    assert len(captured) == 1


@pytest.mark.parametrize("payment_order,paid_amount,configured_price,expected", [
    (True, 99, 1000.01, 42.5),
    (False, 42.5, 1000.01, 42.5),
    (False, None, None, 35.99),
    (False, None, 1000.01, 1000.01),
    (False, None, 9999.99, 9999.99),
])
def test_print_totals_prefer_recorded_payment_then_configured_legacy_price(monkeypatch, payment_order, paid_amount, configured_price, expected):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    book = _book(paid_amount=paid_amount)
    if payment_order:
        book["order_id"] = str(ObjectId())
    captured = []
    def create(payload):
        captured.append(payload)
        return {"status": "RECEIVED"}
    fake, _, _ = _patch_flow(monkeypatch, book, create)
    if configured_price is not None:
        fake.app_settings.doc = {"_id": "pricing", "storybook_price": configured_price}
    fake.orders = SimpleNamespace(find_one=AsyncMock(return_value={"amount": 42.5}))
    asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert captured[0]["orderItems"][0]["retailPrice"] == f"{expected:.2f}"
    if not payment_order and paid_amount is None and configured_price is not None:
        assert fake.settings.doc["print_amount"] == int(round(configured_price * 100))
    if payment_order:
        query = fake.orders.find_one.await_args.args[0]
        assert query["payment_status"] == "paid"
        assert query["user_id"] == "u-1"
        assert query["storybook_id"] == _body().storybook_id


def test_print_claim_is_held_before_pdf_snapshot_is_built(monkeypatch):
    fake, _, _ = _patch_flow(monkeypatch, _book(), lambda payload: {"status": "RECEIVED"})

    def interior(book, spec, output_path=None):
        assert fake.placed is True
        assert fake.storybook_updates[0]["$set"]["approved_for_print"] is True
        if output_path:
            output_path.write_bytes(b"%PDF interior")
        return b"%PDF interior"

    monkeypatch.setattr(print_orders, "build_print_interior_pdf", interior)
    asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))


def test_print_pdf_failure_releases_claim_without_submitting_to_rpi(monkeypatch):
    calls = []
    fake, _, _ = _patch_flow(monkeypatch, _book(), lambda payload: calls.append(payload))

    def interior(*_args):
        raise ValueError("Cannot prepare PDF")

    monkeypatch.setattr(print_orders, "build_print_interior_pdf", interior)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 502
    assert fake.placed is False
    assert not calls and not fake.order_docs


def test_create_print_order_rejects_extra_copies_and_wrong_page_count(monkeypatch):
    calls = []
    _patch_flow(monkeypatch, _book(), lambda payload: calls.append(payload))
    for overrides in ({"quantity": 2}, {"page_count": 10}):
        with pytest.raises(ValidationError):
            _body(**overrides)
    assert not calls


def test_create_print_order_blocks_legacy_page_count_books(monkeypatch):
    calls = []
    _patch_flow(monkeypatch, _book(page_count=10), lambda payload: calls.append(payload))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 409
    assert "earlier format" in exc.value.detail
    assert not calls


def test_create_print_order_requires_payment(monkeypatch):
    _patch_flow(monkeypatch, _book(is_paid=False), lambda payload: {})
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == 402


@pytest.mark.parametrize("failure, releases, status", [
    (RuntimeError("timeout"), False, 502),
    (RpiPrintRejected(409, "duplicate customerOrderId"), False, 502),
    (RpiPrintRejected(500, "server error"), False, 502),
    (RpiPrintRejected(400, "Invalid address"), True, 502),
    (RpiPrintRejected(401, "Unauthorized"), True, 503),
])
def test_create_print_order_handles_rpi_failure(monkeypatch, failure, releases, status):
    def _raise(_payload):
        raise failure

    fake, scrubbed, _ = _patch_flow(monkeypatch, _book(), _raise)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(_body(), current={"_id": "u-1", "email": "jane@example.com"}))
    assert exc.value.status_code == status
    assert bool(scrubbed) is releases
    assert any("$unset" in update for update in fake.storybook_updates) is releases
    assert bool(fake.deleted) is releases
    if not releases:
        assert "contact support" in exc.value.detail
        assert fake.order_updates[-1]["$set"]["status"] == "NEEDS_REVIEW"
        assert fake.placed is True


# ---------- webhook ----------
class _WebhookRequest:
    def __init__(self, payload, token="hook-secret"):
        self.query_params = {"token": token} if token else {}
        self.headers = {}
        self._payload = payload

    async def json(self):
        return self._payload


def _webhook_db(monkeypatch, matched=1, existing=None):
    updates = []

    class _PrintOrders:
        async def find_one(self, _query):
            if not matched:
                return None
            return existing or {"orderId": "print-abc", "email": "", "status": "SUBMITTED", "trackingInfo": {}}

        async def update_one(self, query, update):
            updates.append((query, update))
            return type("Res", (), {"matched_count": matched})()

    class _DB:
        print_orders = _PrintOrders()

    monkeypatch.setattr(print_orders, "db", _DB())
    monkeypatch.setenv("RPI_PRINT_WEBHOOK_SECRET", "hook-secret")
    return updates


def test_rpi_webhook_requires_token(monkeypatch):
    _webhook_db(monkeypatch)
    for token in (None, "wrong"):
        with pytest.raises(HTTPException) as exc:
            asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest({}, token=token)))
        assert exc.value.status_code == 401


def test_rpi_webhook_records_deferred_validation_failure(monkeypatch):
    updates = _webhook_db(monkeypatch)
    payload = {"source": "OrderStoring", "data": {"customerOrderId": "print-abc", "message": "Cover PDF size mismatch"}}
    assert asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest(payload))) == {"ok": True}
    query, update = updates[0]
    assert {"orderId": "print-abc"} in query["$or"]
    assert update["$set"]["status"] == "FAILED"
    assert update["$set"]["statusMessage"] == "Cover PDF size mismatch"


def test_rpi_webhook_returns_404_when_order_missing(monkeypatch):
    _webhook_db(monkeypatch, matched=0)
    payload = {"source": "OrderStatusChanged", "data": {"customerOrderId": "print-zzz", "status": "PRINTING"}}
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest(payload)))
    assert exc.value.status_code == 404


@pytest.mark.parametrize("event,notification", [
    (
        {"order_id": "print-abc", "status": "SHIPPED", "tracking_info": {"tracking_number": "T-123"}},
        "shipment",
    ),
    (
        {"order_id": "print-abc", "status": "FAILED", "message": "Print file rejected"},
        "issue",
    ),
])
def test_rpi_webhook_sends_customer_notifications(monkeypatch, event, notification):
    calls = []
    existing = {
        "_id": "print-id", "orderId": "print-abc", "email": "jane@example.com", "status": "SUBMITTED", "trackingInfo": {},
    }
    _webhook_db(monkeypatch, existing=existing)
    monkeypatch.setattr(print_orders.rpiprint_service, "parse_webhook", lambda _payload: event)
    import email_service
    monkeypatch.setattr(email_service, "is_configured", lambda: True)
    async def notify(order_id, status):
        calls.append((order_id, status))
    monkeypatch.setattr(print_orders, "notify_order", notify)

    assert asyncio.run(print_orders.rpiprint_webhook(_WebhookRequest({}))) == {"ok": True}
    assert calls == [("print-id", event["status"])]


@pytest.mark.parametrize("handler", ["printful_webhook_alias", "printify_webhook_alias", "prodigi_webhook_alias"])
def test_legacy_provider_webhooks_return_gone(handler):
    with pytest.raises(HTTPException) as exc:
        asyncio.run(getattr(print_orders, handler)(_WebhookRequest({})))
    assert exc.value.status_code == 410
