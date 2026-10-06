import asyncio
from urllib.parse import urlparse

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from pymongo.errors import ServerSelectionTimeoutError
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import Response

import payments
from config import configured_frontend_origins
from payments import _require_stripe_configured, _safe_origin_url, stripe
import server

RPI_ENV = {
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


def _set_rpi_env(monkeypatch):
    for name, value in RPI_ENV.items():
        monkeypatch.setenv(name, value)


def test_configured_frontend_origins_default(monkeypatch):
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    origins = configured_frontend_origins()
    assert any(urlparse(origin).hostname == "www.storieswewrote.com" for origin in origins)
    assert "http://localhost:3000" in origins


def test_configured_frontend_origins_from_env(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://frontend.example.test/")
    monkeypatch.setenv("CORS_ORIGINS", "https://preview.example.test, http://localhost:3000")
    origins = configured_frontend_origins()
    assert origins == {
        "https://frontend.example.test",
        "https://preview.example.test",
        "http://localhost:3000",
    }


def test_safe_origin_url_uses_allowed_origin(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://frontend.example.test")
    monkeypatch.setenv("CORS_ORIGINS", "https://preview.example.test")
    assert _safe_origin_url("https://preview.example.test/") == "https://preview.example.test"


def test_safe_origin_url_rejects_unknown_origin(monkeypatch):
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.setenv("CORS_ORIGINS", "https://preview.example.test")
    with pytest.raises(HTTPException) as exc:
        _safe_origin_url("https://evil.example.com")
    assert exc.value.status_code == 400


def test_require_stripe_configured(monkeypatch):
    monkeypatch.setattr(stripe, "api_key", "")
    with pytest.raises(HTTPException) as exc:
        _require_stripe_configured()
    assert exc.value.status_code == 503


def test_payment_status_requires_stripe_configuration_for_pending_checkouts(monkeypatch):
    class _PaymentTransactions:
        async def find_one(self, _query):
            return {
                "session_id": "cs_test_123",
                "user_id": "u-1",
                "status": "initiated",
                "payment_status": "pending",
                "storybook_id": "book-1",
            }

    class _DB:
        payment_transactions = _PaymentTransactions()

    monkeypatch.setattr(payments, "db", _DB())
    monkeypatch.setattr(stripe, "api_key", "")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(payments.payment_status("cs_test_123", current={"_id": "u-1"}))

    assert exc.value.status_code == 503
    assert exc.value.detail == "Payments are not configured. Set STRIPE_SECRET_KEY and redeploy."


@pytest.mark.parametrize("configured_amount", [None, 4250])
def test_create_checkout_uses_stories_we_wrote_fallback_product_name(monkeypatch, configured_amount):
    captured = {}

    def _create_session(**kwargs):
        captured["checkout_kwargs"] = kwargs
        return type("Session", (), {"id": "cs_test_123", "url": "https://checkout.stripe.com/c/pay/cs_test_123"})()

    class _Storybooks:
        async def find_one(self, query):
            assert query["_id"] == payments.ObjectId("507f1f77bcf86cd799439011")
            return {
                "_id": payments.ObjectId("507f1f77bcf86cd799439011"),
                "user_id": "u-1",
                "status": "ready",
                "is_paid": False,
                "page_count": 20,
                "pages": [],
                "custom_prayer": "A legacy prayer page",
                "title": "A Story",
                "recipient_name": "Grace",
            }

    class _Orders:
        async def insert_one(self, doc):
            captured["order_doc"] = doc
            return type("Res", (), {"inserted_id": payments.ObjectId("507f1f77bcf86cd799439012")})()

        async def update_one(self, _query, update):
            captured.setdefault("order_updates", []).append(update)

    class _PaymentTransactions:
        async def insert_one(self, doc):
            captured["payment_tx"] = doc

    class _Settings:
        async def find_one(self, query):
            assert query == {"_id": "pricing"}
            return {"print_amount": configured_amount} if configured_amount else None

    class _LegacySettings:
        async def find_one(self, query):
            assert query == {"_id": "pricing"}
            return None

    class _DB:
        storybooks = _Storybooks()
        orders = _Orders()
        payment_transactions = _PaymentTransactions()
        settings = _Settings()
        app_settings = _LegacySettings()

    monkeypatch.setattr(payments, "db", _DB())
    monkeypatch.setattr(stripe, "api_key", "sk_test_123")
    monkeypatch.setattr(payments.stripe.Price, "list", lambda **_kwargs: type("Prices", (), {"data": []})())
    monkeypatch.setattr(payments.stripe.checkout.Session, "create", _create_session)
    monkeypatch.setenv("FRONTEND_URL", "https://storieswewrote.com")
    monkeypatch.setenv("CORS_ORIGINS", "https://storieswewrote.com")

    response = asyncio.run(
        payments.create_checkout(
            payments.CheckoutRequest(
                storybook_id="507f1f77bcf86cd799439011",
                origin_url="https://storieswewrote.com",
            ),
            current={"_id": "u-1"},
        )
    )

    assert response["session_id"] == "cs_test_123"
    assert captured["checkout_kwargs"]["line_items"][0]["price_data"]["product_data"]["name"].startswith("Stories We Wrote")
    line_items = captured["checkout_kwargs"]["line_items"]
    assert len(line_items) == 1
    assert "Storybook (20 pages" in line_items[0]["price_data"]["product_data"]["name"]
    assert line_items[0]["price_data"]["unit_amount"] == (configured_amount or 3599)
    assert captured["order_doc"]["amount"] == (configured_amount or 3599) / 100
    assert captured["order_doc"]["tier_id"] == "storybook"
    assert captured["order_doc"]["page_count"] == 20
    assert captured["order_doc"]["addons"] == []


def test_on_startup_marks_database_available(monkeypatch):
    async def fake_ping():
        return {"ok": 1}

    async def fake_initialize_database():
        return None

    monkeypatch.setattr(server, "_ping_database", fake_ping)
    monkeypatch.setattr(server, "_initialize_database", fake_initialize_database)
    server.app.state.database_available = False

    asyncio.run(server.on_startup())

    assert server.app.state.database_available is True


def test_on_startup_enters_degraded_mode_without_mongo(monkeypatch):
    async def fake_ping():
        raise ServerSelectionTimeoutError("localhost:27017 refused")

    monkeypatch.setattr(server, "_ping_database", fake_ping)
    server.app.state.database_available = True

    asyncio.run(server.on_startup())

    assert server.app.state.database_available is False


def test_health_payload_reports_configured_integrations(monkeypatch):
    monkeypatch.setenv("MONGO_URL", "mongodb://example.test/storybook")
    monkeypatch.delenv("MONGODB_URI", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "test-stripe-key")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "test-stripe-webhook")
    _set_rpi_env(monkeypatch)
    monkeypatch.setenv("RPI_PRINT_WEBHOOK_URL", "https://api.example.com/api/webhooks/rpiprint")
    monkeypatch.setenv("RPI_PRINT_WEBHOOK_SECRET", "test-rpi-webhook")
    server.app.state.database_available = True

    payload = server._health_payload()

    assert payload["status"] == "ok"
    assert payload["database"] == "available"
    assert payload["integrations"]["mongodb"] == {
        "configured": True,
        "available": True,
        "missing": [],
    }
    assert payload["integrations"]["openai"] == {
        "configured": True,
        "missing": [],
    }
    assert payload["integrations"]["stripe"] == {
        "configured": True,
        "webhook_configured": True,
        "ready": True,
        "missing": [],
    }
    assert payload["integrations"]["rpiprint"] == {
        "configured": True,
        "webhook_configured": True,
        "ready": True,
        "problems": [],
        "webhook_missing": [],
    }
    assert "test-key" not in str(payload) and "test-secret" not in str(payload)


def test_liveness_is_available_in_degraded_mode_without_changing_health_contract(monkeypatch):
    monkeypatch.setattr(server.app.state, "database_available", False)

    client = TestClient(server.app)
    live_response = client.get("/api/live")
    health_response = client.get("/api/health")

    assert live_response.status_code == 200
    assert live_response.json() == {"status": "ok"}
    assert health_response.status_code == 200
    assert health_response.json()["status"] == "degraded"
    assert server._database_optional_path("/api/live")


def test_health_payload_reports_rpi_print_not_ready_without_webhook_secret(monkeypatch):
    _set_rpi_env(monkeypatch)
    monkeypatch.delenv("RPI_PRINT_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("RPI_PRINT_WEBHOOK_SECRET", raising=False)
    server.app.state.database_available = True

    payload = server._health_payload()

    assert payload["integrations"]["rpiprint"] == {
        "configured": True,
        "webhook_configured": False,
        "ready": False,
        "problems": [],
        "webhook_missing": ["RPI_PRINT_WEBHOOK_URL", "RPI_PRINT_WEBHOOK_SECRET"],
    }


def test_health_payload_reports_missing_integrations(monkeypatch):
    for name in (
        "MONGO_URL",
        "MONGODB_URI",
        "OPENAI_API_KEY",
        "STRIPE_SECRET_KEY",
        "STRIPE_WEBHOOK_SECRET",
        *RPI_ENV,
        "RPI_PRINT_WEBHOOK_URL",
        "RPI_PRINT_WEBHOOK_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)
    server.app.state.database_available = False

    payload = server._health_payload()

    assert payload["status"] == "degraded"
    assert payload["database"] == "unavailable"
    assert payload["integrations"]["mongodb"] == {
        "configured": False,
        "available": False,
        "missing": ["MONGO_URL", "MONGODB_URI"],
    }
    assert payload["integrations"]["openai"] == {
        "configured": False,
        "missing": ["OPENAI_API_KEY"],
    }
    assert payload["integrations"]["stripe"] == {
        "configured": False,
        "webhook_configured": False,
        "ready": False,
        "missing": ["STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"],
    }
    rpi = payload["integrations"]["rpiprint"]
    assert rpi["configured"] is False
    assert rpi["ready"] is False
    assert "RPI_PRINT_API_KEY is required" in rpi["problems"]
    assert "RPI_PRINT_SHARED_SECRET is required" in rpi["problems"]
    assert "RPI_PRINT_PRODUCT_SKU is required" in rpi["problems"]
    assert "RPI_PRINT_COVER_WIDTH_IN is required" in rpi["problems"]
    assert rpi["webhook_missing"] == ["RPI_PRINT_WEBHOOK_URL", "RPI_PRINT_WEBHOOK_SECRET"]


def test_initialize_database_creates_user_email_index(monkeypatch):
    calls = []

    class FakeCollection:
        async def create_index(self, field, unique=False, **_kwargs):
            calls.append((field, unique))

    class FakeDB:
        users = FakeCollection()
        storybooks = FakeCollection()
        print_orders = FakeCollection()

    async def fake_seed_admin():
        calls.append(("seed_admin", None))

    monkeypatch.setattr(server, "db", FakeDB())
    monkeypatch.setattr(server, "seed_admin", fake_seed_admin)

    asyncio.run(server._initialize_database())

    assert ("email", True) in calls
    assert ("orderId", True) in calls
    assert ("order_id", True) in calls
    assert ("customerId", False) in calls
    assert ("customer_id", False) in calls
    assert ("printfulOrderId", False) in calls
    assert ("printful_order_id", False) in calls
    assert ("printifyOrderId", False) in calls
    assert ("printify_order_id", False) in calls
    assert ("prodigiJobId", False) in calls
    assert ("prodigi_job_id", False) in calls
    assert ([("orderId", 1), ("customerId", 1)], False) in calls
    assert ([("order_id", 1), ("customer_id", 1)], False) in calls
    assert calls[-1] == ("seed_admin", None)


def test_database_guard_blocks_db_routes_in_degraded_mode():
    async def call_next(_request):
        return Response(status_code=204)

    request = Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/api/storybooks",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    })
    server.app.state.database_available = False

    response = asyncio.run(server.database_guard(request, call_next))

    assert response.status_code == 503


def test_database_guard_returns_safe_json_for_auth_routes_in_degraded_mode():
    async def call_next(_request):
        return Response(status_code=204)

    request = Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "path": "/api/auth/login",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    })
    server.app.state.database_available = False

    response = asyncio.run(server.database_guard(request, call_next))

    assert response.status_code == 503
    assert b"Database is temporarily unavailable" in response.body


def test_database_guard_allows_public_routes_in_degraded_mode():
    async def call_next(_request):
        return Response(status_code=204)

    request = Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/api/health/",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    })
    server.app.state.database_available = False

    response = asyncio.run(server.database_guard(request, call_next))

    assert response.status_code == 204


def test_run_generation_marks_failed_when_images_are_missing(monkeypatch):
    updates = []

    class _Storybooks:
        async def update_one(self, query, update):
            updates.append((query, update))

    class _DB:
        storybooks = _Storybooks()

    async def _fake_load_refs(_photo_ids, _user_id):
        return []

    async def _fake_generate_storybook(_body, _refs, *, preview_only):
        assert preview_only is True
        return {
            "title": "A Story for Grace",
            "subtitle": "",
            "dedication": "",
            "cover_image": "",
            "cover_prompt": "cover",
            "pages": [{"page_number": 1, "text": "test", "illustration_prompt": "prompt", "image_base64": ""}],
            "custom_prayer": "",
            "closing_blessing": "",
            "review_flags": [],
            "needs_review": False,
            "is_preview": True,
        }

    monkeypatch.setattr(server, "db", _DB())
    monkeypatch.setattr(server, "_load_refs", _fake_load_refs)
    monkeypatch.setattr(server, "generate_storybook", _fake_generate_storybook)
    body = server.CreateStoryInput(
        recipient_name="Grace",
        occasion="Birthday Blessing",
        tradition="Catholic",
        values=["kindness"],
        tone="Warm",
        page_count=20,
        art_style="Soft Watercolor",
    )

    asyncio.run(server._run_generation(server.ObjectId("507f1f77bcf86cd799439011"), body, "u-1"))

    status = updates[0][1]["$set"]["status"]
    error = updates[0][1]["$set"]["error"]
    review_flags = updates[0][1]["$set"]["review_flags"]
    cover_image = updates[0][1]["$set"]["cover_image"]
    page_image = updates[0][1]["$set"]["pages"][0]["image_base64"]
    assert status == "failed"
    assert "page 1" in error and "cover" not in error
    assert not any(flag["page"] == 0 for flag in review_flags)
    assert any(flag["page"] == 1 for flag in review_flags)
    assert cover_image == ""
    assert page_image == server.FALLBACK_IMAGE_DATA_URL


def test_run_generation_marks_failed_when_unresolved_review_flags_remain(monkeypatch):
    updates = []

    class _Storybooks:
        async def update_one(self, query, update):
            updates.append((query, update))

    class _DB:
        storybooks = _Storybooks()

    async def _fake_load_refs(_photo_ids, _user_id):
        return []

    async def _fake_generate_storybook(_body, _refs, *, preview_only):
        assert preview_only is True
        return {
            "title": "A Story for Grace",
            "subtitle": "",
            "dedication": "",
            "cover_image": "data:image/jpeg;base64,cover",
            "cover_prompt": "cover",
            "pages": [{"page_number": 1, "text": "test", "illustration_prompt": "prompt", "image_base64": "data:image/jpeg;base64,page1"}],
            "custom_prayer": "",
            "closing_blessing": "",
            "review_flags": [{"page": 1, "issues": ["symbol mismatch"], "regenerated": True, "resolved": False}],
            "needs_review": True,
            "is_preview": True,
        }

    monkeypatch.setattr(server, "db", _DB())
    monkeypatch.setattr(server, "_load_refs", _fake_load_refs)
    monkeypatch.setattr(server, "generate_storybook", _fake_generate_storybook)
    body = server.CreateStoryInput(
        recipient_name="Grace",
        occasion="Birthday Blessing",
        tradition="Catholic",
        values=["kindness"],
        tone="Warm",
        page_count=20,
        art_style="Soft Watercolor",
    )

    asyncio.run(server._run_generation(server.ObjectId("507f1f77bcf86cd799439011"), body, "u-1"))

    status = updates[0][1]["$set"]["status"]
    error = updates[0][1]["$set"]["error"]
    review_flags = updates[0][1]["$set"]["review_flags"]
    assert status == "failed"
    assert "review is still pending" in error
    assert review_flags[0]["resolved"] is False


def test_run_generation_marks_ready_when_review_flags_are_resolved(monkeypatch):
    updates = []

    class _Storybooks:
        async def update_one(self, query, update):
            updates.append((query, update))

    class _DB:
        storybooks = _Storybooks()

    async def _fake_load_refs(_photo_ids, _user_id):
        return []

    async def _fake_generate_storybook(_body, _refs, *, preview_only):
        assert preview_only is True
        return {
            "title": "A Story for Grace",
            "subtitle": "",
            "dedication": "",
            "cover_image": "data:image/jpeg;base64,cover",
            "cover_prompt": "cover",
            "pages": [{"page_number": 1, "text": "test", "illustration_prompt": "prompt", "image_base64": "data:image/jpeg;base64,page1"}],
            "custom_prayer": "",
            "closing_blessing": "",
            "review_flags": [{"page": 1, "issues": ["symbol mismatch"], "regenerated": True, "resolved": True}],
            "needs_review": True,
            "is_preview": True,
        }

    monkeypatch.setattr(server, "db", _DB())
    monkeypatch.setattr(server, "_load_refs", _fake_load_refs)
    monkeypatch.setattr(server, "generate_storybook", _fake_generate_storybook)
    body = server.CreateStoryInput(
        recipient_name="Grace",
        occasion="Birthday Blessing",
        tradition="Catholic",
        values=["kindness"],
        tone="Warm",
        page_count=20,
        art_style="Soft Watercolor",
    )

    asyncio.run(server._run_generation(server.ObjectId("507f1f77bcf86cd799439011"), body, "u-1"))

    status = updates[0][1]["$set"]["status"]
    error = updates[0][1]["$set"]["error"]
    assert status == "ready"
    assert error == ""


def test_coerce_ready_without_images_marks_book_failed(monkeypatch):
    updates = []

    class _Storybooks:
        async def update_one(self, query, update):
            updates.append((query, update))

    class _DB:
        storybooks = _Storybooks()

    monkeypatch.setattr(server, "db", _DB())
    doc = {
        "_id": server.ObjectId("507f1f77bcf86cd799439011"),
        "status": "ready",
        "cover_image": "data:image/jpeg;base64,cover",
        "pages": [{"image_base64": ""}],
        "review_flags": [],
        "needs_review": False,
        "error": "",
    }

    out = asyncio.run(server._coerce_ready_without_images(doc))

    assert out["status"] == "failed"
    assert "page 1" in out["error"]
    assert out["needs_review"] is True
    assert any(flag["page"] == 1 for flag in out["review_flags"])
    assert updates and updates[0][0]["_id"] == doc["_id"]
    assert out["pages"][0]["image_base64"] == server.FALLBACK_IMAGE_DATA_URL


def test_normalize_photo_metadata_trims_and_limits_to_uploaded_photo_order():
    photo_ids = ["p1", "p2"]
    metadata = [
        server.PhotoMetadata(photo_id="p1", person_name=" Akshadha ", role=" child ", description=" curly hair "),
        server.PhotoMetadata(photo_id="p2", person_name=" Priya ", role=" mother ", description=""),
        server.PhotoMetadata(person_name=" Extra ", role="ignore", description="ignore"),
    ]

    out = server._normalize_photo_metadata(photo_ids, metadata)

    assert [item.model_dump() for item in out] == [
        {"photo_id": "p1", "person_name": "Akshadha", "role": "child", "description": "curly hair"},
        {"photo_id": "p2", "person_name": "Priya", "role": "mother", "description": ""},
    ]


def test_normalize_photo_metadata_keeps_backward_compat_when_omitted():
    out = server._normalize_photo_metadata(["p1"], [])
    assert out == []


def test_normalize_photo_metadata_aligns_to_photo_id_when_reordered():
    out = server._normalize_photo_metadata(
        ["p2", "p1"],
        [
            server.PhotoMetadata(photo_id="p1", person_name="Priya", role="mother"),
            server.PhotoMetadata(photo_id="p2", person_name="Akshadha", role="child"),
        ],
    )
    assert [item.model_dump() for item in out] == [
        {"photo_id": "p2", "person_name": "Akshadha", "role": "child", "description": ""},
        {"photo_id": "p1", "person_name": "Priya", "role": "mother", "description": ""},
    ]


def _create_story_db(captured):
    class _Storybooks:
        async def count_documents(self, _query):
            return 0

        async def insert_one(self, doc):
            captured["book"] = doc
            return type("Res", (), {"inserted_id": server.ObjectId("507f1f77bcf86cd799439011")})()

    class _Photos:
        async def find_one(self, query):
            return {"_id": query["_id"], "user_id": "u-1"}

        async def update_many(self, query, update):
            captured["photos"] = (query, update)

    class _Users:
        async def find_one_and_update(self, _query, _update):
            return {"_id": "u-1"}

    class _DB:
        storybooks = _Storybooks()
        photos = _Photos()
        users = _Users()

    return _DB()


def _story_input(**overrides):
    data = dict(
        recipient_name="Grace",
        occasion="Birthday",
        tradition="Christian",
        photo_ids=["507f1f77bcf86cd7994390aa", "507f1f77bcf86cd7994390bb"],
        photo_consent=True,
        front_cover_photo_id="507f1f77bcf86cd7994390aa",
        back_cover_photo_id="507f1f77bcf86cd7994390bb",
        back_cover_message="  Happy   birthday, Grace!  ",
        custom_prayer_request="please add a prayer",
    )
    data.update(overrides)
    return server.CreateStoryInput(**data)


@pytest.mark.parametrize("page_count", [5, 10, 15, 19, 21])
def test_create_storybook_rejects_non_20_page_counts(monkeypatch, page_count):
    captured = {}
    monkeypatch.setattr(server, "db", _create_story_db(captured))
    with pytest.raises(ValidationError):
        _story_input(page_count=page_count)
    assert "book" not in captured


def test_create_storybook_rejects_cover_photo_outside_uploaded_photos(monkeypatch):
    captured = {}
    monkeypatch.setattr(server, "db", _create_story_db(captured))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.create_storybook(
            _story_input(front_cover_photo_id="507f1f77bcf86cd7994390cc"), current={"_id": "u-1"},
        ))
    assert exc.value.status_code == 422
    assert "book" not in captured


def test_create_storybook_defaults_to_20_pages_and_stores_cover_choices(monkeypatch):
    captured = {}
    generation = {}

    async def _fake_generation(_book_id, body, _user_id):
        generation["body"] = body

    monkeypatch.setattr(server, "db", _create_story_db(captured))
    monkeypatch.setattr(server, "_run_generation", _fake_generation)
    async def acquire(_db, _resource):
        return {"_id": "admission:0", "token": "test"}
    monkeypatch.setattr(server, "acquire", acquire)
    async def recover(_book_id):
        pass
    monkeypatch.setattr(server, "recover_new_generations", recover)

    async def _run():
        out = await server.create_storybook(_story_input(), current={"_id": "u-1"})
        await asyncio.sleep(0)
        return out

    out = asyncio.run(_run())
    book = captured["book"]
    assert book["page_count"] == 20
    assert book["tier_id"] == "storybook"
    assert book["front_cover_photo_id"] == "507f1f77bcf86cd7994390aa"
    assert book["back_cover_photo_id"] == "507f1f77bcf86cd7994390bb"
    assert book["back_cover_message"] == "Happy birthday, Grace!"
    assert book["custom_prayer_request"] == ""
    assert book["generation_input"]["page_count"] == 20
    assert book["generation_input"]["custom_prayer_request"] == ""
    assert book["generation_state"] == "queued"
    assert not generation
    assert out["page_count"] == 20


def test_create_checkout_rejects_legacy_page_count_books(monkeypatch):
    class _Storybooks:
        async def find_one(self, _query):
            return {"_id": payments.ObjectId("507f1f77bcf86cd799439011"), "user_id": "u-1", "status": "ready",
                    "is_paid": False, "page_count": 10, "pages": []}

    class _Orders:
        async def insert_one(self, _doc):
            raise AssertionError("no order should be created for legacy formats")

    class _DB:
        storybooks = _Storybooks()
        orders = _Orders()

    monkeypatch.setattr(payments, "db", _DB())
    monkeypatch.setattr(stripe, "api_key", "sk_test_123")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(payments.create_checkout(
            payments.CheckoutRequest(storybook_id="507f1f77bcf86cd799439011", origin_url="https://storieswewrote.com"),
            current={"_id": "u-1"},
        ))
    assert exc.value.status_code == 409
    assert "20-page Storybook" in exc.value.detail
