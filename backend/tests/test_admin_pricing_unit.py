import asyncio

import pytest
from fastapi import HTTPException

import admin
import database
import pricing


class Settings:
    def __init__(self):
        self.doc = None

    async def find_one(self, _query):
        return self.doc

    async def update_one(self, _query, update, upsert=False):
        assert upsert is True
        self.doc = {"_id": "pricing", **update["$set"]}


class Messages:
    def __init__(self):
        self.update = None

    async def update_one(self, query, update):
        self.update = (query, update)


class Database:
    def __init__(self):
        self.app_settings = Settings()


def test_admin_price_updates_public_and_checkout_price(monkeypatch):
    fake_db = Database()
    monkeypatch.setattr(admin, "db", fake_db)
    monkeypatch.setattr(database, "db", fake_db)

    result = asyncio.run(admin.update_pricing({"storybook_price": "42.50"}, _={}))

    assert result["tiers"][0]["price"] == 42.5
    assert asyncio.run(pricing.current_storybook_price()) == 42.5
    asyncio.run(admin.update_pricing({"storybook_price": 9999.99}, _={}))
    assert asyncio.run(pricing.current_storybook_price()) == 9999.99


def test_admin_can_resolve_and_reopen_support_tickets(monkeypatch):
    messages = Messages()
    monkeypatch.setattr(admin, "db", type("DB", (), {"contact_messages": messages})())
    message_id = "507f1f77bcf86cd799439011"

    asyncio.run(admin.mark_message(message_id, {"resolved": True}, _={}))
    assert messages.update[1]["$set"]["resolved"] is True
    assert messages.update[1]["$set"]["resolved_at"]

    asyncio.run(admin.mark_message(message_id, {"resolved": False}, _={}))
    assert messages.update[1]["$set"] == {"resolved": False, "resolved_at": None}


@pytest.mark.parametrize("value", [0, 0.001, -1, 10000, "not a price", float("nan"), True])
def test_admin_price_rejects_invalid_amount(value):
    with pytest.raises(HTTPException) as exc:
        asyncio.run(admin.update_pricing({"storybook_price": value}, _={}))
    assert exc.value.status_code == 422
