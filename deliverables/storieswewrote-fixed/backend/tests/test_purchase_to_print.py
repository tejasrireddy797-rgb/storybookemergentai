"""End-to-end test of Stories We Wrote purchase-to-print flow against preview URL.

Flow:
  1. Register fresh TEST_ user via /api/auth/register
  2. Seed an unpaid, ready storybook directly in Mongo -> POST /api/payments/checkout
     and assert a real Stripe checkout URL is returned.
  3. Seed a PAID, ready storybook (with order doc) directly -> POST /api/print-orders
     and record the RPI Print response / error.

Preview Mongo is local to this container (MONGO_URL=mongodb://localhost:27017,
DB_NAME=test_database), so we seed via pymongo instead of waiting on OpenAI image
generation.
"""
import base64
import io
import os
import time
import uuid
from datetime import datetime, timezone

import pytest
import requests
from bson import ObjectId
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://my-landing-6--4fqimewe.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")

mongo = MongoClient(MONGO_URL)
db = mongo[DB_NAME]


def _now():
    return datetime.now(timezone.utc).isoformat()


def _tiny_png_b64() -> str:
    # 1x1 transparent PNG
    data = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\x00\x01"
        b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    return base64.b64encode(data).decode()


@pytest.fixture(scope="module")
def user_token():
    email = f"TEST_p2p_{uuid.uuid4().hex[:8]}@storieswewrote.com"
    r = requests.post(f"{API}/auth/register", json={
        "name": "TEST Purchase Flow",
        "email": email,
        "password": "TestPass123!",
    }, timeout=20)
    assert r.status_code in (200, 201), f"register failed: {r.status_code} {r.text}"
    data = r.json()
    token = data.get("token") or data.get("access_token")
    user = data.get("user") or {}
    user_id = user.get("id") or user.get("_id")
    if not user_id:
        # look it up in mongo
        u = db.users.find_one({"email": email.lower()})
        user_id = str(u["_id"]) if u else None
    assert token and user_id, f"missing token/user_id: {data}"
    yield {"token": token, "user_id": user_id, "email": email}


def _seed_storybook(user_id: str, *, is_paid: bool):
    img = _tiny_png_b64()
    pages = [
        {"page_number": i + 1, "text": f"Page {i+1} text.", "illustration_prompt": "", "image_base64": img, "image_reviewed": True}
        for i in range(18)
    ]
    doc = {
        "user_id": user_id,
        "title": "TEST Storybook",
        "subtitle": "",
        "dedication": "For testing",
        "recipient_name": "Test Child",
        "occasion": "Birthday",
        "tradition": "Christian",
        "values": ["love"],
        "tone": "Warm & Heartfelt",
        "art_style": "Soft Watercolor",
        "bible_verse": "",
        "bible_reference": "",
        "page_count": 20,
        "tier_id": "storybook",
        "custom_prayer_request": "",
        "custom_prayer": "",
        "photo_ids": [],
        "photo_notes": "",
        "photo_metadata": [],
        "front_cover_photo_id": "",
        "back_cover_photo_id": "",
        "back_cover_message": "Happy Birthday, Test Child!",
        "cover_image": img,
        "back_cover_image": img,
        "pages": pages,
        "closing_blessing": "With love, today and always.",
        "review_flags": [],
        "needs_review": False,
        "status": "ready",
        "error": "",
        "is_paid": is_paid,
        "is_preview": False,
        "generation_input": {},
        "metadata_revision": 0,
        "created_at": _now(),
    }
    if is_paid:
        doc["paid_at"] = _now()
        doc["paid_amount"] = 35.99
    res = db.storybooks.insert_one(doc)
    return str(res.inserted_id)


@pytest.fixture(scope="module")
def created_ids():
    ids = {"storybooks": [], "orders": [], "print_orders": [], "user_email": None}
    yield ids
    # cleanup
    for sid in ids["storybooks"]:
        try:
            db.storybooks.delete_one({"_id": ObjectId(sid)})
        except Exception:
            pass
    for oid in ids["orders"]:
        try:
            db.orders.delete_one({"_id": ObjectId(oid)})
        except Exception:
            pass
    for pid in ids["print_orders"]:
        try:
            if ObjectId.is_valid(pid):
                db.print_orders.delete_one({"_id": ObjectId(pid)})
            else:
                db.print_orders.delete_one({"orderId": pid})
        except Exception:
            pass
    if ids["user_email"]:
        db.users.delete_one({"email": ids["user_email"].lower()})


def test_01_health_integrations_ready():
    r = requests.get(f"{API}/health", timeout=15)
    assert r.status_code == 200
    j = r.json()
    integ = j.get("integrations", {})
    assert integ["stripe"]["ready"] is True, integ["stripe"]
    assert integ["rpiprint"]["ready"] is True, integ["rpiprint"]
    print("Integrations ready:", {k: v.get("ready") for k, v in integ.items() if isinstance(v, dict)})


def test_02_stripe_checkout_creates_real_session(user_token, created_ids):
    created_ids["user_email"] = user_token["email"]
    sid = _seed_storybook(user_token["user_id"], is_paid=False)
    created_ids["storybooks"].append(sid)

    headers = {"Authorization": f"Bearer {user_token['token']}"}
    # Production origin (storieswewrote.com) is in DEFAULT_FRONTEND_ORIGINS -> allowed.
    payload = {"storybook_id": sid, "origin_url": "https://storieswewrote.com"}
    r = requests.post(f"{API}/payments/checkout", json=payload, headers=headers, timeout=30)
    print("checkout status:", r.status_code, "body:", r.text[:800])
    assert r.status_code == 200, f"checkout failed: {r.status_code} {r.text}"
    data = r.json()
    assert "checkout_url" in data
    url = data["checkout_url"]
    print("Stripe checkout URL:", url)
    # Real Stripe domains
    assert "stripe.com" in url, f"Unexpected checkout URL domain: {url}"
    assert data.get("session_id", "").startswith("cs_"), f"Unexpected session id: {data.get('session_id')}"
    if data.get("order_id"):
        created_ids["orders"].append(data["order_id"])


def test_02b_checkout_falls_back_for_unlisted_origin(user_token, created_ids):
    # Unlisted origin -> payments._safe_origin_url falls back to FRONTEND_URL if set.
    # If FRONTEND_URL is unset and origin is not whitelisted, expect 400.
    sid = _seed_storybook(user_token["user_id"], is_paid=False)
    created_ids["storybooks"].append(sid)
    headers = {"Authorization": f"Bearer {user_token['token']}"}
    r = requests.post(
        f"{API}/payments/checkout",
        json={"storybook_id": sid, "origin_url": "https://evil.example.com"},
        headers=headers,
        timeout=20,
    )
    print("unlisted-origin status:", r.status_code, "body:", r.text[:400])
    assert r.status_code in (200, 400), f"unexpected status: {r.status_code} {r.text}"
    if r.status_code == 200:
        data = r.json()
        if data.get("order_id"):
            created_ids["orders"].append(data["order_id"])
        print("Fallback to FRONTEND_URL in effect (origin silently swapped).")


def test_03_print_order_submits_to_rpi(user_token, created_ids):
    sid = _seed_storybook(user_token["user_id"], is_paid=True)
    created_ids["storybooks"].append(sid)
    # Also create a matching paid orders doc so print_order's payment check passes
    order_doc = {
        "user_id": user_token["user_id"],
        "storybook_id": sid,
        "amount": 35.99,
        "currency": "usd",
        "status": "paid",
        "payment_status": "paid",
        "paid_at": _now(),
        "created_at": _now(),
        "updated_at": _now(),
        "session_id": f"cs_test_{uuid.uuid4().hex}",
    }
    order_res = db.orders.insert_one(order_doc)
    created_ids["orders"].append(str(order_res.inserted_id))
    db.storybooks.update_one({"_id": ObjectId(sid)}, {"$set": {"order_id": str(order_res.inserted_id)}})

    headers = {"Authorization": f"Bearer {user_token['token']}"}
    body = {
        "storybook_id": sid,
        "page_count": 20,
        "quantity": 1,
        "approved_for_print": True,
        "shipping_address": {
            "name": "TEST Recipient",
            "street1": "123 Test St",
            "street2": "",
            "city": "Austin",
            "state_code": "TX",
            "country_code": "US",
            "postcode": "78701",
            "phone_number": "5125550100",
        },
        "contact_email": user_token["email"],
        "shipping_level": "MAIL",
    }
    # Use localhost backend to bypass Cloudflare preview edge timeout (print order
    # takes longer than the edge's limit).
    local_api = os.environ.get("LOCAL_API", "http://localhost:8001/api")
    r = requests.post(f"{local_api}/print-orders", json=body, headers=headers, timeout=180)
    print("print-orders status:", r.status_code)
    print("print-orders body:", r.text[:1500])

    # BUG B fix verification: the old 502 "Could not prepare print files" must be GONE.
    assert "Could not prepare print files" not in r.text, (
        "REGRESSION: BUG B returned — PDF upload / asset URL still failing: " + r.text[:400]
    )

    if r.status_code == 201:
        data = r.json()
        print("RPI order created:", data)
        if data.get("id"):
            created_ids["print_orders"].append(data["id"])
        assert data.get("provider") == "rpiprint"
        assert data.get("orderId")
        interior_url = data.get("interiorUrl") or data.get("interior_url")
        cover_url = data.get("coverUrl") or data.get("cover_url")
        print("interiorUrl:", interior_url)
        print("coverUrl:", cover_url)
        assert interior_url and "/api/print-orders/assets/interior/" in interior_url
        assert cover_url and "/api/print-orders/assets/cover/" in cover_url
        for u in (interior_url, cover_url):
            path = u.split("/api/", 1)[1]
            resp = requests.get(f"http://localhost:8001/api/{path}", timeout=60)
            print("asset", u, "->", resp.status_code, resp.headers.get("content-type"))
            assert resp.status_code == 200
            assert "pdf" in (resp.headers.get("content-type") or "").lower()
            assert resp.content[:4] == b"%PDF"
    else:
        # The PDF upload succeeded (BUG B fix held) but RPI itself rejected the order.
        # Capture the RPI error verbatim for the report.
        print("NOTE: PDF upload succeeded (BUG B fix verified). RPI submission failed:")
        print("  HTTP", r.status_code, r.text[:1500])
        # Verify the asset serving endpoint independently by creating a minimal
        # print_orders record in Mongo + uploading a stub PDF through the backend's
        # storage adapter, then GET'ing the signed URL.
        import sys
        sys.path.insert(0, "/app/backend")
        from storage import put_object, APP_NAME  # type: ignore
        token = uuid.uuid4().hex
        order_id = f"print-test-{uuid.uuid4().hex[:8]}"
        stub = b"%PDF-1.4\n%stub\n%%EOF\n"
        path = f"{APP_NAME}/print-orders/{order_id}/interior.pdf"
        put_object(path, stub, "application/pdf")
        db.print_orders.insert_one({
            "assetToken": token, "orderId": order_id,
            "status": "TEST", "createdAt": _now(), "updatedAt": _now(),
        })
        created_ids["print_orders"].append(order_id)  # mongo cleanup by orderId
        # Fetch via the backend asset endpoint
        resp = requests.get(
            f"http://localhost:8001/api/print-orders/assets/interior/{token}/interior.pdf",
            timeout=30,
        )
        print("stub asset fetch:", resp.status_code, resp.headers.get("content-type"))
        assert resp.status_code == 200
        assert "pdf" in (resp.headers.get("content-type") or "").lower()
        assert resp.content.startswith(b"%PDF"), "backend did not serve PDF bytes"
        pytest.fail(
            f"RPI submission returned HTTP {r.status_code}: {r.text[:800]} "
            "(PDF asset upload/serving verified independently; failure is in RPI itself)."
        )
