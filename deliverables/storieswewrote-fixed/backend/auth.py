import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database import db
from models import LoginInput, RegisterInput

JWT_ALGORITHM = "HS256"
bearer_scheme = HTTPBearer(auto_error=False)

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def _secret() -> str:
    secret = (os.environ.get("JWT_SECRET") or "").strip()
    if secret:
        return secret
    if os.environ.get("APP_ENV") == "production" or os.environ.get("NODE_ENV") == "production":
        raise RuntimeError("JWT_SECRET is not configured")
    return "dev-jwt-secret-change-me"


def create_access_token(user_id: str, email: str) -> str:
    try:
        secret = _secret()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured. Set JWT_SECRET.") from exc
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
        "type": "access",
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def _public_user(user: dict) -> dict:
    is_admin_claim = bool(user.get("is_admin") or user.get("isAdmin") or user.get("admin"))
    role = user.get("role", "admin" if is_admin_claim else "user")
    return {
        "id": str(user["_id"]),
        "name": user.get("name", ""),
        "email": user["email"],
        "role": role,
        "is_admin": is_admin_claim or str(role).lower() == "admin",
    }


async def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    token = None
    if creds and creds.credentials:
        token = creds.credentials
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, _secret(), algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        if not ObjectId.is_valid(payload.get("sub", "")):
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured. Set JWT_SECRET.") from exc
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


def _set_cookie(response: Response, token: str):
    response.set_cookie(
        key="access_token", value=token, httponly=True, secure=True,
        samesite="lax", max_age=604800, path="/",
    )


MAX_FAILED = 5
LOCKOUT_MINUTES = 15


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else request.client.host if request.client else "unknown")


async def _check_lockout(identifier: str):
    rec = await db.login_attempts.find_one({"identifier": identifier})
    if rec and rec.get("count", 0) >= MAX_FAILED:
        locked_until = datetime.fromisoformat(rec["locked_until"]) if rec.get("locked_until") else None
        if locked_until and locked_until > datetime.now(timezone.utc):
            raise HTTPException(status_code=429, detail="Too many failed attempts. Please try again in 15 minutes.")
        await db.login_attempts.delete_one({"identifier": identifier})


async def _record_failure(identifier: str):
    now = datetime.now(timezone.utc)
    rec = await db.login_attempts.find_one_and_update(
        {"identifier": identifier},
        {"$inc": {"count": 1}, "$set": {"updated_at": now.isoformat()}},
        upsert=True, return_document=True,
    )
    if rec and rec.get("count", 0) >= MAX_FAILED:
        await db.login_attempts.update_one(
            {"identifier": identifier},
            {"$set": {"locked_until": (now + timedelta(minutes=LOCKOUT_MINUTES)).isoformat()}},
        )


@auth_router.post("/register")
async def register(body: RegisterInput, response: Response):
    email = body.email.lower().strip()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    doc = {
        "name": body.name.strip(),
        "email": email,
        "password_hash": hash_password(body.password),
        "role": "user",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await db.users.insert_one(doc)
    doc["_id"] = result.inserted_id
    token = create_access_token(str(result.inserted_id), email)
    _set_cookie(response, token)
    return {"user": _public_user(doc), "token": token}


@auth_router.post("/login")
async def login(body: LoginInput, response: Response, request: Request):
    email = body.email.lower().strip()
    identifier = f"{_client_ip(request)}:{email}"
    await _check_lockout(identifier)
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user["password_hash"]):
        await _record_failure(identifier)
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    await db.login_attempts.delete_one({"identifier": identifier})
    token = create_access_token(str(user["_id"]), email)
    _set_cookie(response, token)
    return {"user": _public_user(user), "token": token}


@auth_router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    return {"ok": True}


@auth_router.get("/me")
async def me(current=Depends(get_current_user)):
    return {"user": _public_user(current)}


async def seed_admin():
    await db.users.create_index("email", unique=True)
    await db.login_attempts.create_index("identifier")
    admin_email = os.environ.get("ADMIN_EMAIL", "").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if not admin_email or len(admin_password) < 8:
        return
    existing = await db.users.find_one({"email": admin_email})
    if existing is None:
        await db.users.insert_one({
            "name": "Admin",
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "is_admin": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    else:
        update = {}
        if not verify_password(admin_password, existing["password_hash"]):
            update["password_hash"] = hash_password(admin_password)
        has_admin_claim = bool(existing.get("is_admin") or existing.get("isAdmin") or existing.get("admin"))
        if not has_admin_claim:
            update["is_admin"] = True
        if str(existing.get("role", "")).lower() != "admin":
            update["role"] = "admin"
        if update:
            await db.users.update_one({"email": admin_email}, {"$set": update})
