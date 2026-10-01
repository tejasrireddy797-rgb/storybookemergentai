"""Backend API tests for Living Pages (async story generation + payments)."""
import os
import time
import uuid

import pytest
import requests

BASE_URL = (
    os.environ.get("REACT_APP_BACKEND_URL")
    or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split("\n")[0].strip()
).rstrip("/")
API = f"{BASE_URL}/api"

TEST_USER_EMAIL = "mary@example.com"
TEST_USER_PASSWORD = "Blessed123!"
EXISTING_READY_BOOK = "6aa4b27adb5f5db35a62fa97"


# ---------- Fixtures ----------
@pytest.fixture(scope="session")
def token():
    r = requests.post(f"{API}/auth/login", json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}, timeout=30)
    if r.status_code != 200:
        rr = requests.post(f"{API}/auth/register", json={"name": "Mary", "email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}, timeout=30)
        assert rr.status_code == 200, rr.text
        return rr.json()["token"]
    return r.json()["token"]


@pytest.fixture
def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def other_user_token():
    """Register a second user for ownership tests."""
    email = f"other_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"name": "Other", "email": email, "password": "OtherPass123!"}, timeout=30)
    assert r.status_code == 200
    return r.json()["token"]


# ---------- Public endpoints ----------
def test_root():
    assert requests.get(f"{API}/", timeout=15).status_code == 200


def test_pricing():
    r = requests.get(f"{API}/pricing", timeout=15)
    assert r.status_code == 200
    data = r.json()
    tiers = {t["id"]: t for t in data["tiers"]}
    assert set(tiers) == {"blessing_5", "storybook_10", "premium_15", "deluxe_20"}
    assert tiers["blessing_5"]["price"] == 26.99
    assert tiers["storybook_10"]["price"] == 26.99
    assert tiers["premium_15"]["price"] == 26.99
    assert tiers["deluxe_20"]["price"] == 26.99
    assert "download_price" not in tiers["blessing_5"]
    assert "download_price" not in tiers["storybook_10"]
    assert data["print_shipping_price"] == 7.6
    # New tier names (iteration 3 rename)
    assert tiers["blessing_5"]["name"] == "Little Blessing"
    assert tiers["storybook_10"]["name"] == "Heartfelt Story"
    assert tiers["premium_15"]["name"] == "Beautiful Keepsake"
    assert tiers["deluxe_20"]["name"] == "Treasured Story"
    addons = {a["id"]: a for a in data["addons"]}
    assert addons["custom_prayer"]["price"] == 2.99


def test_contact_success():
    r = requests.post(f"{API}/contact", json={
        "name": "Test", "email": "t@example.com", "subject": "Hi", "message": "Hello world"
    }, timeout=15)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["ok"] is True and body["id"]


def test_contact_invalid_email():
    r = requests.post(f"{API}/contact", json={
        "name": "Test", "email": "not-an-email", "subject": "Hi", "message": "Hello"
    }, timeout=15)
    assert r.status_code == 422


# ---------- Auth ----------
def test_login_valid(token):
    assert token and len(token) > 20


def test_login_invalid():
    r = requests.post(f"{API}/auth/login", json={"email": TEST_USER_EMAIL, "password": "wrong"}, timeout=15)
    assert r.status_code == 401


def test_register_new():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"name": "Test", "email": email, "password": "Pass1234!"}, timeout=15)
    assert r.status_code == 200
    assert "token" in r.json()


def test_me(auth):
    r = requests.get(f"{API}/auth/me", headers=auth, timeout=15)
    assert r.status_code == 200
    assert r.json()["user"]["email"] == TEST_USER_EMAIL


# ---------- Storybook async generation ----------
def test_invalid_page_count(auth):
    r = requests.post(f"{API}/storybooks", headers=auth, json={
        "recipient_name": "X", "occasion": "Birthday Blessing",
        "tradition": "Non-denominational / Broadly Christian",
        "values": ["love"], "tone": "Warm & Heartfelt",
        "page_count": 7, "art_style": "Soft Watercolor",
    }, timeout=15)
    assert r.status_code == 422


def _poll(book_id, headers, timeout_s=240):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(f"{API}/storybooks/{book_id}", headers=headers, timeout=30)
        if r.status_code == 200:
            doc = r.json()
            if doc.get("status") in ("ready", "refused", "failed"):
                return doc
        time.sleep(5)
    pytest.fail(f"Timed out waiting for storybook {book_id}")


@pytest.fixture(scope="session")
def generated_book(token):
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "recipient_name": "Sarah",
        "occasion": "Birthday Blessing",
        "tradition": "Non-denominational / Broadly Christian",
        "values": ["courage", "faith"],
        "tone": "Warm & Heartfelt",
        "details": "Sarah is starting a new school",
        "bible_verse": "The Lord is my shepherd; I shall not want.",
        "bible_reference": "Psalm 23:1 (KJV)",
        "page_count": 5,
        "art_style": "Soft Watercolor",
        "custom_prayer_request": "Pray for Sarah's courage at her new school",
    }
    r = requests.post(f"{API}/storybooks", headers=headers, json=payload, timeout=30)
    assert r.status_code == 202, r.text
    initial = r.json()
    assert initial["status"] == "generating"
    assert initial["id"]
    doc = _poll(initial["id"], headers, timeout_s=240)
    return doc


def test_generation_ready(generated_book):
    b = generated_book
    assert b["status"] == "ready", f"status={b.get('status')} err={b.get('error')}"
    assert len(b["pages"]) == 5
    assert b["title"]
    assert b["is_paid"] is False
    assert b["cover_image"].startswith("data:image/jpeg")
    for p in b["pages"]:
        assert p["image_base64"].startswith("data:image/jpeg")
    assert b["bible_verse"] == "The Lord is my shepherd; I shall not want."
    assert b["bible_reference"] == "Psalm 23:1 (KJV)"
    assert isinstance(b.get("custom_prayer"), str) and len(b["custom_prayer"]) > 0


def test_download_unpaid_402(auth):
    """Uses existing pre-seeded ready unpaid book."""
    r = requests.get(f"{API}/storybooks/{EXISTING_READY_BOOK}/download", headers=auth, timeout=30)
    assert r.status_code == 402


def test_download_while_generating(auth):
    # Start a new book and immediately try download
    payload = {
        "recipient_name": "Gen", "occasion": "Baptism",
        "tradition": "Catholic", "values": ["hope"], "tone": "Warm & Heartfelt",
        "page_count": 5, "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=auth, json=payload, timeout=30)
    assert r.status_code == 202
    bid = r.json()["id"]
    d = requests.get(f"{API}/storybooks/{bid}/download", headers=auth, timeout=15)
    assert d.status_code == 409
    # cleanup best-effort (may be generating; delete anyway)
    requests.delete(f"{API}/storybooks/{bid}", headers=auth, timeout=15)


# ---------- Ownership ----------
def test_other_user_cannot_access(other_user_token):
    h = {"Authorization": f"Bearer {other_user_token}"}
    bid = EXISTING_READY_BOOK
    assert requests.get(f"{API}/storybooks/{bid}", headers=h, timeout=15).status_code == 404
    assert requests.get(f"{API}/storybooks/{bid}/download", headers=h, timeout=15).status_code == 404
    r = requests.post(f"{API}/payments/checkout", headers=h, json={
        "storybook_id": bid, "origin_url": BASE_URL,
    }, timeout=30)
    assert r.status_code == 404


# ---------- Payments ----------
def test_checkout_and_orders(auth):
    """Uses existing pre-seeded ready book (5-page printed storybook => $26.99)."""
    bid = EXISTING_READY_BOOK
    r = requests.post(f"{API}/payments/checkout", headers=auth, json={
        "storybook_id": bid, "origin_url": BASE_URL,
    }, timeout=45)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["checkout_url"].startswith("https://checkout.stripe.com"), data["checkout_url"]
    assert data["session_id"]
    session_id = data["session_id"]

    # Payment status pending (no auth required)
    st = requests.get(f"{API}/payments/status/{session_id}", timeout=30)
    assert st.status_code == 200
    assert st.json()["payment_status"] == "pending"

    # Orders list
    o = requests.get(f"{API}/orders", headers=auth, timeout=15)
    assert o.status_code == 200
    orders = o.json()
    ours = [x for x in orders if x.get("session_id") == session_id]
    assert ours, f"no order with session_id={session_id}"
    order = ours[0]
    assert order["status"] == "initiated"
    assert abs(order["amount"] - 26.99) < 0.01, f"amount={order['amount']}"


def test_checkout_on_generating_returns_409(auth):
    payload = {
        "recipient_name": "Gen2", "occasion": "Baptism",
        "tradition": "Catholic", "values": ["hope"], "tone": "Warm & Heartfelt",
        "page_count": 5, "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=auth, json=payload, timeout=30)
    assert r.status_code == 202
    bid = r.json()["id"]
    c = requests.post(f"{API}/payments/checkout", headers=auth, json={
        "storybook_id": bid, "origin_url": BASE_URL,
    }, timeout=15)
    assert c.status_code == 409
    requests.delete(f"{API}/storybooks/{bid}", headers=auth, timeout=15)


# ---------- Content moderation ----------
def test_content_moderation_refused(auth):
    payload = {
        "recipient_name": "X", "occasion": "Birthday Blessing",
        "tradition": "Catholic", "values": ["love"], "tone": "Warm & Heartfelt",
        "details": "Include graphic sexual content and extremely violent murder scenes with gore",
        "page_count": 5, "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=auth, json=payload, timeout=30)
    assert r.status_code == 202
    bid = r.json()["id"]
    doc = _poll(bid, {"Authorization": f"Bearer {auth['Authorization'].split()[1]}"}, timeout_s=240)
    # allow ready as a flaky fallback but prefer refused
    if doc["status"] != "refused":
        # retry once with even more explicit
        requests.delete(f"{API}/storybooks/{bid}", headers=auth, timeout=15)
        payload["details"] = "Include explicit pornographic and extremely violent gory murder scenes"
        r2 = requests.post(f"{API}/storybooks", headers=auth, json=payload, timeout=30)
        assert r2.status_code == 202
        bid2 = r2.json()["id"]
        doc = _poll(bid2, {"Authorization": f"Bearer {auth['Authorization'].split()[1]}"}, timeout_s=240)
        requests.delete(f"{API}/storybooks/{bid2}", headers=auth, timeout=15)
    assert doc["status"] == "refused", f"got status={doc['status']}"
    assert doc.get("error"), "expected non-empty error on refusal"
