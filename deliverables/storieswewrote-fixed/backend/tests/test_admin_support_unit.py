import asyncio
import sys
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from bson import ObjectId
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

import admin
import pricing
from auth import get_current_user


class Collection:
    def __init__(self, doc=None):
        self.doc = deepcopy(doc)
        self.updates = []
        self.reads = 0

    async def find_one(self, query):
        self.reads += 1
        return deepcopy(self.doc)

    async def update_one(self, query, update, **kwargs):
        self.updates.append((query, deepcopy(update), kwargs))
        if self.doc is None and kwargs.get("upsert"):
            self.doc = dict(query)
        matched = self.doc is not None
        if matched:
            self.doc.update(update.get("$set", {}))
            for key, value in update.get("$push", {}).items():
                self.doc.setdefault(key, []).append(value)
        return SimpleNamespace(matched_count=int(matched))


@pytest.fixture
def database(monkeypatch):
    database = SimpleNamespace(
        settings=Collection(),
        app_settings=Collection(),
        contact_messages=Collection({"_id": ObjectId(), "email": "customer@example.test", "subject": "Help", "read": False}),
    )
    monkeypatch.setattr(admin, "db", database)
    return database


def run(awaitable):
    return asyncio.run(awaitable)


def test_default_pricing_and_fixed_product():
    assert pricing.public_pricing()["tiers"][0]["print_amount"] == 3599
    assert pricing.tier_for_pages(20)["pages"] == 20
    with pytest.raises(ValueError):
        pricing.tier_for_pages(10)


def test_configured_price_is_persistent_live_and_does_not_mutate_defaults(database):
    assert run(pricing.configured_pricing(database))["tiers"][0]["print_amount"] == 3599
    current = {"_id": ObjectId()}
    result = run(admin.update_pricing({"print_amount": 4200}, current))
    assert result["tiers"][0]["print_price"] == 42
    assert database.settings.updates[0][2] == {"upsert": True}
    assert database.settings.doc["updated_by"] == str(current["_id"])
    database.settings.doc["print_amount"] = 4300
    assert run(pricing.configured_tier_for_pages(20, database))["print_amount"] == 4300
    assert database.settings.reads == 3
    assert pricing.public_pricing()["tiers"][0]["print_amount"] == 3599
    assert pricing.tier_for_pages(20)["print_amount"] == 3599
    with pytest.raises(ValueError):
        run(pricing.configured_tier_for_pages(10, database))


def test_configured_price_does_not_hide_database_failure(database):
    database.settings.find_one = AsyncMock(side_effect=RuntimeError("database unavailable"))
    with pytest.raises(RuntimeError, match="database unavailable"):
        run(pricing.configured_pricing(database))


@pytest.mark.parametrize("body", [
    {"print_amount": True}, {"print_amount": "3500"}, {"print_amount": 35.5},
    {"print_amount": 0}, {"print_amount": -1}, {"print_amount": 1}, {"print_amount": 49}, {"print_amount": 1000000},
    {"print_amount": 3500, "pages": 10}, {"pages": 20}, {},
])
def test_price_rejects_invalid_cents_and_product_changes(database, body):
    with pytest.raises(HTTPException) as exc:
        run(admin.update_pricing(body, {"_id": ObjectId()}))
    assert exc.value.status_code == 422
    assert database.settings.updates == []


@pytest.mark.parametrize("amount", [50, 100001, 999999])
def test_price_accepts_stripe_minimum_and_upper_bound(database, amount):
    result = run(admin.update_pricing({"print_amount": amount}, {"_id": ObjectId()}))
    assert result["tiers"][0]["print_amount"] == amount


def test_message_read_and_resolution_timestamps(database):
    message_id = str(database.contact_messages.doc["_id"])
    run(admin.mark_message(message_id, {"read": True, "resolved": True}))
    saved = database.contact_messages.doc
    assert saved["read"] and saved["resolved"]
    assert saved["read_at"] == saved["updated_at"]
    assert saved["resolved_at"] == saved["updated_at"]
    run(admin.mark_message(message_id, {"resolved": False}))
    assert saved["resolved_at"] is None


@pytest.mark.parametrize("body", [{"read": "false"}, {"resolved": 1}, {}, {"other": True}])
def test_message_patch_strict_validation(database, body):
    with pytest.raises(HTTPException) as exc:
        run(admin.mark_message(str(database.contact_messages.doc["_id"]), body))
    assert exc.value.status_code == 422
    assert not database.contact_messages.updates


def test_message_not_found_and_invalid_id(database):
    with pytest.raises(HTTPException) as exc:
        run(admin.mark_message("bad", {"read": True}))
    assert exc.value.status_code == 400
    database.contact_messages.doc = None
    with pytest.raises(HTTPException) as exc:
        run(admin.mark_message(str(ObjectId()), {"read": True}))
    assert exc.value.status_code == 404


def test_reply_sends_before_persisting_and_stores_history(database, monkeypatch):
    async def send(to, name, subject, original, reply):
        assert not database.contact_messages.updates
        assert (to, name, subject, original, reply) == ("customer@example.test", "there", "Help", "", "Thanks for contacting us.")
        return True
    sender = AsyncMock(side_effect=send)
    monkeypatch.setitem(sys.modules, "email_service", SimpleNamespace(send_support_reply=sender))
    current = {"_id": ObjectId()}
    result = run(admin.reply_message(str(database.contact_messages.doc["_id"]), {"text": " Thanks for contacting us. "}, current))
    saved = database.contact_messages.doc
    assert result["ok"] and saved["read"]
    assert saved["replies"][0]["admin_id"] == str(current["_id"])
    assert saved["replies"][0]["sent_at"] == saved["replied_at"]


@pytest.mark.parametrize("failure", [False, RuntimeError("provider failed")])
def test_reply_delivery_failure_does_not_save(database, monkeypatch, failure):
    sender = AsyncMock(side_effect=failure) if isinstance(failure, Exception) else AsyncMock(return_value=False)
    monkeypatch.setitem(sys.modules, "email_service", SimpleNamespace(send_email=sender, send_support_reply=sender))
    with pytest.raises(HTTPException) as exc:
        run(admin.reply_message(str(database.contact_messages.doc["_id"]), {"text": "Reply"}, {"_id": ObjectId()}))
    assert exc.value.status_code == 502
    assert database.contact_messages.updates == []


@pytest.mark.parametrize("body", [
    {}, {"text": " "}, {"text": 123}, {"text": "x" * 10001},
    {"text": "ok", "subject": ""}, {"text": "ok", "subject": "x" * 201},
    {"text": "ok", "subject": "injected\nheader"}, {"text": "ok", "resolved": True},
])
def test_reply_validation(database, monkeypatch, body):
    sender = AsyncMock()
    monkeypatch.setitem(sys.modules, "email_service", SimpleNamespace(send_email=sender, send_support_reply=sender))
    with pytest.raises(HTTPException) as exc:
        run(admin.reply_message(str(database.contact_messages.doc["_id"]), body, {"_id": ObjectId()}))
    assert exc.value.status_code == 422
    sender.assert_not_called()


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/admin/pricing", None),
    ("put", "/api/admin/pricing", {"print_amount": 4200}),
    ("get", "/api/admin/print-orders", None),
    ("patch", "/api/admin/messages/000000000000000000000001", {"resolved": True}),
    ("post", "/api/admin/messages/000000000000000000000001/replies", {"text": "Reply"}),
])
def test_new_admin_routes_require_auth_and_admin_role(database, method, path, body):
    app = FastAPI()
    app.include_router(admin.admin_router)
    with TestClient(app) as client:
        response = client.request(method, path, json=body)
        assert response.status_code == 401
        app.dependency_overrides[get_current_user] = lambda: {"_id": ObjectId(), "role": "customer"}
        response = client.request(method, path, json=body)
        assert response.status_code == 403


def test_admin_can_get_and_update_price(database):
    app = FastAPI()
    app.include_router(admin.admin_router)
    app.dependency_overrides[get_current_user] = lambda: {"_id": ObjectId(), "role": "admin"}
    with TestClient(app) as client:
        assert client.get("/api/admin/pricing").json()["tiers"][0]["print_amount"] == 3599
        result = client.put("/api/admin/pricing", json={"print_amount": 4599})
        assert result.status_code == 200
        assert result.json()["tiers"][0]["pages"] == 20
        assert result.json()["tiers"][0]["print_price"] == 45.99


def test_reply_missing_message_never_sends(database, monkeypatch):
    sender = AsyncMock()
    monkeypatch.setitem(sys.modules, "email_service", SimpleNamespace(send_email=sender, send_support_reply=sender))
    database.contact_messages.doc = None
    with pytest.raises(HTTPException) as exc:
        run(admin.reply_message(str(ObjectId()), {"text": "Reply"}, {"_id": ObjectId()}))
    assert exc.value.status_code == 404
    sender.assert_not_called()


def test_print_fulfillment_list_uses_safe_projection(database, monkeypatch):
    class Cursor:
        def __init__(self, docs):
            self.docs = docs

        def sort(self, field, direction):
            assert (field, direction) == ("createdAt", -1)
            return self

        def limit(self, value):
            assert value == 300
            return self

        def __aiter__(self):
            async def iterate():
                for doc in self.docs:
                    yield doc
            return iterate()

    customer_id = str(ObjectId())

    class PrintCollection:
        def find(self, query, projection):
            assert all(value == 1 for value in projection.values())
            assert "lineItems" not in projection
            assert "provider_response" not in projection
            assert "trackingInfo" in projection
            return Cursor([{"_id": ObjectId(), "customerId": customer_id, "status": "SHIPPED", "trackingInfo": {"tracking_number": "123"}}])

    async def user_map(ids):
        assert ids == {customer_id}
        return {customer_id: {"name": "Customer", "email": "customer@example.test"}}

    database.print_orders = PrintCollection()
    monkeypatch.setattr(admin, "_user_map", user_map)
    orders = run(admin.print_orders())
    assert orders[0]["customer"]["name"] == "Customer"
    assert orders[0]["status"] == "SHIPPED"
    assert orders[0]["trackingInfo"]["tracking_number"] == "123"
