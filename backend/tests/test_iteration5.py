"""Iteration 5 security-fix tests for Living Pages backend.

Covers:
- Stripe webhook 503 when STRIPE_WEBHOOK_SECRET not configured (forged payload has no effect).
- Login brute-force lockout at 5 fails / identifier = ip:email.
- Password policy: reject <8 chars on register.
- Payment status auth + ownership (401 / 404 / 200).
- Contact rate limit: 5 per IP per hour → 6th 429.
- Storybook generation quotas: concurrency 2 → 429 on 3rd, daily 6 → 429.
- Set-Cookie SameSite=Lax + HttpOnly on login.
- Regression: mary login, list storybooks, download paid book, public share, pricing.
"""
import os
import re
import time
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient
from bson import ObjectId

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")


def _read_env(path: str) -> dict:
    out = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            v = v.strip().strip('"').strip("'")
            out[k.strip()] = v
    return out


ENV = _read_env("/app/backend/.env")
MONGO_URL = ENV["MONGO_URL"]
DB_NAME = ENV["DB_NAME"]

MARY = {"email": "mary@example.com", "password": "Blessed123!"}
ADMIN = {"email": "admin@storybook.faith", "password": "Grace123!"}
PAID_BOOK = "6aa4b27adb5f5db35a62fa97"
SHARE_TOKEN = "MbuBCkBji7Rt54en9MozeXIq"


@pytest.fixture(scope="session")
def mongo():
    client = MongoClient(MONGO_URL)
    yield client[DB_NAME]
    client.close()


def _login(email, password):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password})
    return r


@pytest.fixture(scope="session")
def mary_token():
    r = _login(**MARY)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="session")
def admin_token():
    r = _login(**ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["token"]


# ---------------- Stripe webhook 503 ----------------
class TestStripeWebhook:
    def test_webhook_forged_without_sig_returns_503(self, mongo):
        payload = {
            "id": "evt_forged", "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_forged_notreal", "payment_status": "paid", "payment_intent": "pi_x"}},
        }
        r = requests.post(f"{BASE_URL}/api/stripe/webhook", json=payload)
        assert r.status_code == 503, r.text
        # verify no order/tx created for cs_forged
        assert mongo.payment_transactions.find_one({"session_id": "cs_forged_notreal"}) is None
        assert mongo.orders.find_one({"session_id": "cs_forged_notreal"}) is None

    def test_webhook_forged_with_sig_returns_503(self):
        r = requests.post(
            f"{BASE_URL}/api/stripe/webhook",
            data=b'{"id":"evt","type":"checkout.session.completed","data":{"object":{"id":"cs_x"}}}',
            headers={"stripe-signature": "t=1,v1=deadbeef", "content-type": "application/json"},
        )
        assert r.status_code == 503


# ---------------- Password policy ----------------
class TestPasswordPolicy:
    def test_register_short_password_422(self):
        r = requests.post(f"{BASE_URL}/api/auth/register", json={
            "name": "Short", "email": f"short-{uuid.uuid4().hex[:8]}@example.com", "password": "abc1234"
        })
        assert r.status_code == 422, r.text

    def test_register_valid_password_success(self, mongo):
        email = f"quota-{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{BASE_URL}/api/auth/register", json={
            "name": "Quota User", "email": email, "password": "GoodPass8!"
        })
        assert r.status_code in (200, 201), r.text
        data = r.json()
        assert "token" in data and data["user"]["email"] == email
        pytest.quota_email = email
        pytest.quota_token = data["token"]
        pytest.quota_user_id = data["user"]["id"]


# ---------------- Brute-force lockout ----------------
class TestBruteForce:
    def test_lockout_after_5_fails_then_mary_still_ok(self, mongo):
        email = f"bf-{uuid.uuid4().hex[:8]}@example.com"
        for i in range(5):
            r = _login(email, "WrongPass1!")
            assert r.status_code == 401, f"attempt {i} got {r.status_code}"
        r6 = _login(email, "WrongPass1!")
        assert r6.status_code == 429, r6.text
        assert "Too many failed attempts" in r6.json().get("detail", "")

        # Even with a would-be correct password (user doesn't exist but identifier locked)
        r7 = _login(email, "AnyPassword!")
        assert r7.status_code == 429

        # Different identifier still works
        r_mary = _login(**MARY)
        assert r_mary.status_code == 200

        # cleanup
        mongo.login_attempts.delete_many({"identifier": {"$regex": f":{re.escape(email)}$"}})


# ---------------- Cookie flags ----------------
class TestCookieFlags:
    def test_set_cookie_has_samesite_lax_httponly(self):
        r = _login(**MARY)
        assert r.status_code == 200
        set_cookie = r.headers.get("set-cookie", "")
        assert "access_token=" in set_cookie
        assert "httponly" in set_cookie.lower()
        assert "samesite=lax" in set_cookie.lower()


# ---------------- Payment status auth+ownership ----------------
class TestPaymentStatusAuth:
    def test_unauth_401(self):
        r = requests.get(f"{BASE_URL}/api/payments/status/cs_anything")
        assert r.status_code == 401

    def test_other_user_404(self, mary_token, admin_token, mongo):
        # Find mary's session_id from payment_transactions
        tx = mongo.payment_transactions.find_one({"user_id": {"$exists": True}, "storybook_id": PAID_BOOK})
        if not tx or not tx.get("session_id"):
            # try mary's orders
            r = requests.get(f"{BASE_URL}/api/orders", headers={"Authorization": f"Bearer {mary_token}"})
            assert r.status_code == 200
            orders = r.json()
            sess = next((o.get("session_id") for o in orders if o.get("session_id")), None)
        else:
            sess = tx["session_id"]
        if not sess:
            pytest.skip("no session_id available for mary")

        r_own = requests.get(f"{BASE_URL}/api/payments/status/{sess}", headers={"Authorization": f"Bearer {mary_token}"})
        assert r_own.status_code == 200
        assert "payment_status" in r_own.json()

        r_other = requests.get(f"{BASE_URL}/api/payments/status/{sess}", headers={"Authorization": f"Bearer {admin_token}"})
        assert r_other.status_code == 404


# ---------------- Contact rate limit ----------------
class TestContactRateLimit:
    def test_contact_5ok_then_429(self):
        # Use unique client IP header so we don't clobber other tests
        ip = f"10.99.{uuid.uuid4().int % 255}.{uuid.uuid4().int % 255}"
        headers = {"X-Forwarded-For": ip}
        payload = {"name": "Tester", "email": "t@example.com", "message": "Hello there friend"}
        for i in range(5):
            r = requests.post(f"{BASE_URL}/api/contact", json=payload, headers=headers)
            assert r.status_code == 201, f"attempt {i}: {r.status_code} {r.text}"
        r6 = requests.post(f"{BASE_URL}/api/contact", json=payload, headers=headers)
        assert r6.status_code == 429


# ---------------- Generation quotas ----------------
class TestGenerationQuotas:
    def _payload(self, title_suffix=""):
        return {
            "recipient_name": f"Kid{title_suffix}",
            "occasion": "birthday",
            "tradition": "christian",
            "values": ["kindness"],
            "tone": "gentle",
            "art_style": "watercolor",
            "bible_verse": "For God so loved the world",
            "bible_reference": "John 3:16",
            "page_count": 5,
            "photo_consent": False,
        }

    def test_concurrency_and_daily_cap(self, mongo):
        assert getattr(pytest, "quota_token", None), "requires TestPasswordPolicy to run first"
        token = pytest.quota_token
        uid = pytest.quota_user_id
        h = {"Authorization": f"Bearer {token}"}

        # 1st and 2nd creations → 202
        r1 = requests.post(f"{BASE_URL}/api/storybooks", json=self._payload("A"), headers=h)
        assert r1.status_code == 202, r1.text
        r2 = requests.post(f"{BASE_URL}/api/storybooks", json=self._payload("B"), headers=h)
        assert r2.status_code == 202, r2.text

        # 3rd while both generating → 429 with concurrency message
        r3 = requests.post(f"{BASE_URL}/api/storybooks", json=self._payload("C"), headers=h)
        assert r3.status_code == 429, r3.text
        assert "being created" in r3.json().get("detail", "").lower() or "wait" in r3.json().get("detail", "").lower()

        # Mark the 2 generating storybooks as failed (halt LLM work usage for quota-slot)
        mongo.storybooks.update_many(
            {"user_id": uid, "status": "generating"},
            {"$set": {"status": "failed", "error": "test-halt"}},
        )
        # Insert 6 ready docs (created_at now) for daily cap
        now_iso = datetime.now(timezone.utc).isoformat()
        inserted_ids = []
        for i in range(6):
            res = mongo.storybooks.insert_one({
                "user_id": uid, "title": f"seed {i}", "status": "ready",
                "created_at": now_iso, "page_count": 5, "recipient_name": "X",
                "pages": [], "is_paid": False,
            })
            inserted_ids.append(res.inserted_id)

        r_day = requests.post(f"{BASE_URL}/api/storybooks", json=self._payload("D"), headers=h)
        assert r_day.status_code == 429, r_day.text
        assert "day" in r_day.json().get("detail", "").lower() or "per day" in r_day.json().get("detail", "").lower()

        # Cleanup: remove all quota-user storybooks
        mongo.storybooks.delete_many({"user_id": uid})
        mongo.photos.delete_many({"user_id": uid})


# ---------------- Regression ----------------
class TestRegression:
    def test_mary_login_and_list(self, mary_token):
        r = requests.get(f"{BASE_URL}/api/storybooks", headers={"Authorization": f"Bearer {mary_token}"})
        assert r.status_code == 200
        ids = [b["id"] for b in r.json()]
        assert PAID_BOOK in ids

    def test_download_paid_pdf(self, mary_token):
        r = requests.get(f"{BASE_URL}/api/storybooks/{PAID_BOOK}/download?format=pdf",
                         headers={"Authorization": f"Bearer {mary_token}"})
        assert r.status_code == 200
        assert r.headers.get("content-type", "").startswith("application/pdf")
        assert len(r.content) > 1000

    def test_public_share(self):
        r = requests.get(f"{BASE_URL}/api/shared/{SHARE_TOKEN}")
        assert r.status_code == 200
        assert "pages" in r.json() or "title" in r.json()

    def test_pricing(self):
        r = requests.get(f"{BASE_URL}/api/pricing")
        assert r.status_code == 200
