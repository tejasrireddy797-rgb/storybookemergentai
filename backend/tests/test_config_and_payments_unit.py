import pytest
from fastapi import HTTPException

from config import configured_frontend_origins
from payments import _require_stripe_configured, _safe_origin_url, stripe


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
