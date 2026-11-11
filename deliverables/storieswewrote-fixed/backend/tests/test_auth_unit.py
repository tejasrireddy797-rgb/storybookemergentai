import asyncio

import jwt
import pytest
from bson import ObjectId
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import Request

import auth


def _request():
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/api/auth/me",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    })


def test_get_current_user_accepts_valid_bearer_token(monkeypatch):
    user_id = ObjectId()
    token = jwt.encode(
        {"sub": str(user_id), "email": "user@example.com", "type": "access"},
        "test-secret",
        algorithm=auth.JWT_ALGORITHM,
    )

    class _Users:
        async def find_one(self, query):
            assert query["_id"] == user_id
            return {"_id": user_id, "email": "user@example.com", "role": "user"}

    class _DB:
        users = _Users()

    monkeypatch.setattr(auth, "db", _DB())
    monkeypatch.setattr(auth, "_secret", lambda: "test-secret")

    current = asyncio.run(
        auth.get_current_user(
            _request(),
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
        )
    )

    assert current["email"] == "user@example.com"


def test_create_access_token_returns_503_when_secret_missing(monkeypatch):
    def _raise():
        raise RuntimeError("JWT_SECRET is not configured")

    monkeypatch.setattr(auth, "_secret", _raise)

    with pytest.raises(HTTPException) as exc:
        auth.create_access_token("u1", "user@example.com")
    assert exc.value.status_code == 503
    assert exc.value.detail == "Authentication is not configured. Set JWT_SECRET."


def test_get_current_user_returns_503_when_secret_missing(monkeypatch):
    token = "header.payload.signature"

    def _raise():
        raise RuntimeError("JWT_SECRET is not configured")

    monkeypatch.setattr(auth, "_secret", _raise)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            auth.get_current_user(
                _request(),
                HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
            )
        )

    assert exc.value.status_code == 503
    assert exc.value.detail == "Authentication is not configured. Set JWT_SECRET."


def test_seed_admin_normalizes_existing_role_and_admin_flag(monkeypatch):
    updates = []

    class _Users:
        async def create_index(self, *_args, **_kwargs):
            return None

        async def find_one(self, query):
            if query == {"email": "admin@example.com"}:
                return {
                    "_id": ObjectId(),
                    "email": "admin@example.com",
                    "password_hash": "existing-hash",
                    "role": "user",
                    "is_admin": False,
                }
            return None

        async def update_one(self, query, update):
            updates.append((query, update))

    class _Attempts:
        async def create_index(self, *_args, **_kwargs):
            return None

    class _DB:
        users = _Users()
        login_attempts = _Attempts()

    monkeypatch.setattr(auth, "db", _DB())
    monkeypatch.setattr(auth, "verify_password", lambda *_args, **_kwargs: True)
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "longenough")

    asyncio.run(auth.seed_admin())

    assert updates == [
        (
            {"email": "admin@example.com"},
            {"$set": {"is_admin": True, "role": "admin"}},
        )
    ]
