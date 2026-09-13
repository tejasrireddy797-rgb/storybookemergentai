"""Admin dashboard backend tests (iteration 6)."""
import os
import time
import pytest
import requests
from datetime import datetime, timezone

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "admin@storybook.faith", "password": "Grace123!"}
USER = {"email": "mary@example.com", "password": "Blessed123!"}


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds, timeout=15)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def admin_token():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def user_token():
    return _login(USER)


@pytest.fixture(scope="module")
def admin_h(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="module")
def user_h(user_token):
    return {"Authorization": f"Bearer {user_token}"}


ADMIN_ENDPOINTS = [
    ("GET", "/admin/stats"),
    ("GET", "/admin/messages"),
    ("PATCH", "/admin/messages/000000000000000000000000"),
    ("GET", "/admin/orders"),
    ("GET", "/admin/flagged"),
    ("PATCH", "/admin/flagged/000000000000000000000000"),
]


# Auth matrix: 401 without token, 403 as user, 2xx as admin
@pytest.mark.parametrize("method,path", ADMIN_ENDPOINTS)
def test_admin_endpoints_require_auth(method, path):
    r = requests.request(method, f"{API}{path}", json={"read": True, "reviewed": True}, timeout=15)
    assert r.status_code == 401, f"{method} {path} expected 401 got {r.status_code}"


@pytest.mark.parametrize("method,path", ADMIN_ENDPOINTS)
def test_admin_endpoints_forbid_non_admin(method, path, user_h):
    r = requests.request(method, f"{API}{path}", json={"read": True, "reviewed": True}, headers=user_h, timeout=15)
    assert r.status_code == 403, f"{method} {path} expected 403 got {r.status_code} {r.text[:200]}"


@pytest.mark.parametrize("method,path", ADMIN_ENDPOINTS)
def test_admin_endpoints_ok_for_admin(method, path, admin_h):
    r = requests.request(method, f"{API}{path}", json={"read": True, "reviewed": True}, headers=admin_h, timeout=15)
    # PATCH on non-existent id should still be 200 (no match update) since ObjectId is valid
    assert r.status_code == 200, f"{method} {path} expected 200 got {r.status_code} {r.text[:200]}"


# Stats shape
def test_stats_shape(admin_h):
    r = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15)
    assert r.status_code == 200
    data = r.json()
    for k in ["users", "storybooks", "paid_orders", "revenue", "unread_messages", "flagged"]:
        assert k in data, f"missing {k}"
    assert isinstance(data["users"], int)
    assert isinstance(data["storybooks"], int)
    assert isinstance(data["unread_messages"], int)


# Contact -> admin messages flow (uses 1 contact submission of allowed 5/hr)
def test_contact_message_flow(admin_h):
    subj = f"TEST_admin_flow_{int(time.time())}"
    payload = {
        "name": "Iter6 Tester",
        "email": "iter6@example.com",
        "subject": subj,
        "message": "Automated admin flow test message.",
    }
    cr = requests.post(f"{API}/contact", json=payload, timeout=15)
    assert cr.status_code in (200, 201), f"contact POST {cr.status_code} {cr.text[:200]}"

    # baseline stats
    s0 = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15).json()
    unread0 = s0["unread_messages"]

    msgs = requests.get(f"{API}/admin/messages", headers=admin_h, timeout=15).json()
    assert isinstance(msgs, list) and msgs, "no messages returned"
    top = msgs[0]
    assert top["subject"] == subj, f"expected top subject {subj}, got {top.get('subject')}"
    assert top.get("read") is False
    assert "ip" not in top, "'ip' field should be stripped"
    mid = top["id"]

    # mark read
    r = requests.patch(f"{API}/admin/messages/{mid}", headers=admin_h, json={"read": True}, timeout=15)
    assert r.status_code == 200
    s1 = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15).json()
    assert s1["unread_messages"] == unread0 - 1, f"unread should decrement: {unread0} -> {s1['unread_messages']}"

    # restore
    r = requests.patch(f"{API}/admin/messages/{mid}", headers=admin_h, json={"read": False}, timeout=15)
    assert r.status_code == 200
    s2 = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15).json()
    assert s2["unread_messages"] == unread0


# Orders enrichment
def test_orders_customer_enriched(admin_h):
    r = requests.get(f"{API}/admin/orders", headers=admin_h, timeout=15)
    assert r.status_code == 200
    orders = r.json()
    assert isinstance(orders, list)
    for o in orders:
        assert "customer" in o
    marys = [o for o in orders if o.get("customer", {}).get("email") == USER["email"]]
    assert marys, "expected mary to have at least one order"


# Flagged flow: insert if empty, verify shape, patch reviewed, delete test doc
def test_flagged_flow(admin_h):
    from pymongo import MongoClient
    from bson import ObjectId

    mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017").strip('"').strip("'")
    db_name = os.environ.get("DB_NAME", "test_database").strip('"').strip("'")
    if not mongo_url or not db_name:
        # read from backend .env
        with open("/app/backend/.env") as f:
            for line in f:
                if line.startswith("MONGO_URL"):
                    mongo_url = line.split("=", 1)[1].strip().strip('"').strip("'")
                if line.startswith("DB_NAME"):
                    db_name = line.split("=", 1)[1].strip().strip('"').strip("'")
    client = MongoClient(mongo_url)
    dbh = client[db_name]

    mary = dbh.users.find_one({"email": USER["email"]})
    assert mary, "mary user missing"
    mary_id = str(mary["_id"])

    test_doc_id = None
    existing = requests.get(f"{API}/admin/flagged", headers=admin_h, timeout=15).json()
    if not existing:
        doc = {
            "user_id": mary_id,
            "status": "refused",
            "error": "test reason",
            "recipient_name": "Test",
            "occasion": "Birthday Blessing",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        ins = dbh.storybooks.insert_one(doc)
        test_doc_id = ins.inserted_id

    try:
        flagged = requests.get(f"{API}/admin/flagged", headers=admin_h, timeout=15).json()
        assert flagged, "no flagged items after insert"
        f0 = flagged[0]
        assert f0["status"] in ("refused", "failed")
        assert "pages" not in f0
        assert "cover_image" not in f0
        assert "error" in f0
        assert "customer" in f0

        s0 = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15).json()
        pre = s0["flagged"]

        r = requests.patch(f"{API}/admin/flagged/{f0['id']}", headers=admin_h, json={"reviewed": True, "note": "ok"}, timeout=15)
        assert r.status_code == 200
        s1 = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15).json()
        assert s1["flagged"] == pre - 1, f"flagged count should drop: {pre} -> {s1['flagged']}"
    finally:
        if test_doc_id is not None:
            dbh.storybooks.delete_one({"_id": test_doc_id})


# Regression: pricing public
def test_pricing_public():
    r = requests.get(f"{API}/pricing", timeout=15)
    assert r.status_code == 200
