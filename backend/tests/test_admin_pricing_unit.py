import asyncio

import pytest
from fastapi import HTTPException
from types import SimpleNamespace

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
        if self.doc is None:
            self.doc = {"_id": "pricing", **update.get("$setOnInsert", {})}
        self.doc.update(update.get("$set", {}))
        for key in update.get("$unset", {}):
            self.doc.pop(key, None)


class Messages:
    def __init__(self):
        self.update = None

    async def update_one(self, query, update):
        self.update = (query, update)
        return SimpleNamespace(matched_count=1)


class Database:
    def __init__(self):
        self.settings = Settings()
        self.app_settings = Settings()


def test_admin_price_updates_public_and_checkout_price(monkeypatch):
    fake_db = Database()
    monkeypatch.setattr(admin, "db", fake_db)
    monkeypatch.setattr(database, "db", fake_db)

    result = asyncio.run(admin.update_pricing({"storybook_price": "42.50"}, current={}))

    assert result["tiers"][0]["price"] == 42.5
    assert asyncio.run(pricing.current_storybook_price()) == 42.5
    assert asyncio.run(pricing.configured_tier_for_pages(20, fake_db))["print_amount"] == 4250
    assert fake_db.settings.doc["print_amount"] == 4250
    assert "storybook_price" not in fake_db.settings.doc
    asyncio.run(admin.update_pricing({"storybook_price": 9999.99}, current={}))
    assert asyncio.run(pricing.current_storybook_price()) == 9999.99


def test_admin_can_resolve_and_reopen_support_tickets(monkeypatch):
    messages = Messages()
    monkeypatch.setattr(admin, "db", type("DB", (), {"contact_messages": messages})())
    message_id = "507f1f77bcf86cd799439011"

    asyncio.run(admin.mark_message(message_id, {"resolved": True}, _={}))
    assert messages.update[1]["$set"]["resolved"] is True
    assert messages.update[1]["$set"]["resolved_at"]

    asyncio.run(admin.mark_message(message_id, {"resolved": False}, _={}))
    assert messages.update[1]["$set"]["resolved"] is False
    assert messages.update[1]["$set"]["resolved_at"] is None
    assert messages.update[1]["$set"]["updated_at"]


@pytest.mark.parametrize("value", [0, 0.001, 0.49, -1, 10000, "not a price", float("nan"), True])
def test_admin_price_rejects_invalid_amount(value):
    with pytest.raises(HTTPException) as exc:
        asyncio.run(admin.update_pricing({"storybook_price": value}, current={}))
    assert exc.value.status_code == 422


@pytest.mark.parametrize("legacy_price", [42.5, 1000.01, 9999.99])
def test_legacy_dollar_settings_share_the_canonical_checkout_price(monkeypatch, legacy_price):
    fake_db = Database()
    fake_db.app_settings.doc = {"_id": "pricing", "storybook_price": legacy_price}
    monkeypatch.setattr(database, "db", fake_db)
    amount = int(round(legacy_price * 100))
    assert asyncio.run(pricing.current_storybook_price()) == legacy_price
    assert asyncio.run(pricing.configured_tier_for_pages(20, fake_db))["print_amount"] == amount
    assert fake_db.settings.doc["print_amount"] == amount
    fake_db.app_settings.doc["storybook_price"] = 99
    assert asyncio.run(pricing.current_storybook_price()) == legacy_price
    fake_db.settings.doc["print_amount"] = 4300
    assert asyncio.run(pricing.current_storybook_price()) == 43


def test_canonical_price_wins_over_legacy_settings(monkeypatch):
    fake_db = Database()
    fake_db.settings.doc = {"_id": "pricing", "print_amount": 4500}
    fake_db.app_settings.doc = {"_id": "pricing", "storybook_price": 99}
    monkeypatch.setattr(database, "db", fake_db)
    assert asyncio.run(pricing.current_storybook_price()) == 45


def test_legacy_migration_never_overwrites_concurrent_admin_price(monkeypatch):
    fake_db = Database()
    fake_db.app_settings.doc = {"_id": "pricing", "storybook_price": 42.5}
    migrate = fake_db.settings.update_one

    async def concurrent_update(query, update, **kwargs):
        fake_db.settings.doc = {"_id": "pricing", "print_amount": 4600}
        await migrate(query, update, **kwargs)

    monkeypatch.setattr(fake_db.settings, "update_one", concurrent_update)
    assert asyncio.run(pricing.configured_pricing(fake_db))["tiers"][0]["print_amount"] == 4600


@pytest.mark.parametrize("price", [0.49, 10000])
def test_unsupported_legacy_price_is_not_silently_reset(price):
    fake_db = Database()
    fake_db.app_settings.doc = {"_id": "pricing", "storybook_price": price}
    with pytest.raises(ValueError):
        asyncio.run(pricing.configured_pricing(fake_db))
    assert fake_db.settings.doc is None
