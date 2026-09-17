import asyncio

import pytest
from fastapi import HTTPException
from pymongo.errors import ServerSelectionTimeoutError
from starlette.requests import Request
from starlette.responses import Response

from config import configured_frontend_origins
from payments import _require_stripe_configured, _safe_origin_url, stripe
import server


def test_configured_frontend_origins_default(monkeypatch):
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    origins = configured_frontend_origins()
    assert "https://www.storieswewrote.com" in origins
    assert "http://localhost:3000" in origins


def test_configured_frontend_origins_from_env(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://www.storieswewrote.com/")
    monkeypatch.setenv("CORS_ORIGINS", "https://storieswewrote-frontend.onrender.com, http://localhost:3000")
    origins = configured_frontend_origins()
    assert origins == {
        "https://www.storieswewrote.com",
        "https://storieswewrote-frontend.onrender.com",
        "http://localhost:3000",
    }


def test_safe_origin_url_uses_allowed_origin(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://www.storieswewrote.com")
    monkeypatch.setenv("CORS_ORIGINS", "https://storieswewrote-frontend.onrender.com")
    assert _safe_origin_url("https://storieswewrote-frontend.onrender.com/") == "https://storieswewrote-frontend.onrender.com"


def test_safe_origin_url_rejects_unknown_origin(monkeypatch):
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.setenv("CORS_ORIGINS", "https://storieswewrote-frontend.onrender.com")
    with pytest.raises(HTTPException) as exc:
        _safe_origin_url("https://evil.example.com")
    assert exc.value.status_code == 400


def test_require_stripe_configured(monkeypatch):
    monkeypatch.setattr(stripe, "api_key", "")
    with pytest.raises(HTTPException) as exc:
        _require_stripe_configured()
    assert exc.value.status_code == 503


def test_on_startup_marks_database_available(monkeypatch):
    async def fake_ping(_name):
        return {"ok": 1}

    async def fake_seed_admin():
        return None

    monkeypatch.setattr(server.client.admin, "command", fake_ping)
    monkeypatch.setattr(server, "seed_admin", fake_seed_admin)
    server.app.state.database_available = False

    asyncio.run(server.on_startup())

    assert server.app.state.database_available is True


def test_on_startup_enters_degraded_mode_without_mongo(monkeypatch):
    async def fake_ping(_name):
        raise ServerSelectionTimeoutError("localhost:27017 refused")

    monkeypatch.setattr(server.client.admin, "command", fake_ping)
    server.app.state.database_available = True

    asyncio.run(server.on_startup())

    assert server.app.state.database_available is False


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


def test_database_guard_allows_public_routes_in_degraded_mode():
    async def call_next(_request):
        return Response(status_code=204)

    request = Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/api/pricing",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    })
    server.app.state.database_available = False

    response = asyncio.run(server.database_guard(request, call_next))

    assert response.status_code == 204
