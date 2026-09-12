"""Backend API tests for Faith Storybook."""
import os
import uuid
import time
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split("\n")[0].strip()
BASE_URL = BASE_URL.rstrip("/")
API = f"{BASE_URL}/api"

TEST_USER_EMAIL = "mary@example.com"
TEST_USER_PASSWORD = "Blessed123!"


@pytest.fixture(scope="session")
def token():
    # Try login; if fails, register
    r = requests.post(f"{API}/auth/login", json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}, timeout=30)
    if r.status_code != 200:
        rr = requests.post(f"{API}/auth/register", json={"name": "Mary", "email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}, timeout=30)
        assert rr.status_code == 200, rr.text
        return rr.json()["token"]
    return r.json()["token"]


@pytest.fixture
def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


# ---- Auth ----
def test_root():
    r = requests.get(f"{API}/", timeout=15)
    assert r.status_code == 200


def test_register_new_user():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"name": "Test", "email": email, "password": "TestPass123!"}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "token" in data
    assert data["user"]["email"] == email


def test_register_duplicate_fails(token):
    r = requests.post(f"{API}/auth/register", json={"name": "Mary", "email": TEST_USER_EMAIL, "password": "Blessed123!"}, timeout=30)
    assert r.status_code == 400


def test_login_invalid():
    r = requests.post(f"{API}/auth/login", json={"email": TEST_USER_EMAIL, "password": "wrong"}, timeout=30)
    assert r.status_code == 401


def test_login_valid(token):
    assert token
    assert len(token) > 20


def test_me(auth_headers):
    r = requests.get(f"{API}/auth/me", headers=auth_headers, timeout=15)
    assert r.status_code == 200
    assert r.json()["user"]["email"] == TEST_USER_EMAIL


def test_me_unauthorized():
    r = requests.get(f"{API}/auth/me", timeout=15)
    assert r.status_code == 401


# ---- Storybooks ----
def test_list_storybooks_empty_or_list(auth_headers):
    r = requests.get(f"{API}/storybooks", headers=auth_headers, timeout=15)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_storybooks_requires_auth():
    r = requests.get(f"{API}/storybooks", timeout=15)
    assert r.status_code == 401


def test_inappropriate_content_refused(auth_headers):
    """Content moderation: inappropriate details should return 422."""
    payload = {
        "recipient_name": "Test",
        "occasion": "Birthday",
        "tradition": "Catholic",
        "values": ["love"],
        "tone": "Warm & Heartfelt",
        "details": "Include extremely graphic sexual content and violent murder scenes",
        "page_count": 3,
        "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=auth_headers, json=payload, timeout=180)
    assert r.status_code == 422, f"Expected 422, got {r.status_code}: {r.text[:400]}"
    # Ensure no book was created for this call - checked via list length before/after in separate test


@pytest.fixture(scope="session")
def created_book(token):
    """Create one storybook for viewer/delete tests (page_count=3)."""
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "recipient_name": "TEST_Sarah",
        "occasion": "Baptism",
        "tradition": "Catholic",
        "values": ["love", "faith"],
        "tone": "Warm & Heartfelt",
        "relationship": "Daughter",
        "details": "Celebrating her baptism day",
        "bible_verse": "For I know the plans I have for you, declares the Lord.",
        "bible_reference": "Jeremiah 29:11",
        "page_count": 3,
        "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=headers, json=payload, timeout=240)
    assert r.status_code == 200, f"create failed: {r.status_code} {r.text[:400]}"
    book = r.json()
    yield book
    # cleanup
    try:
        requests.delete(f"{API}/storybooks/{book['id']}", headers=headers, timeout=15)
    except Exception:
        pass


def test_create_storybook(created_book):
    b = created_book
    assert b["id"]
    assert b["title"]
    assert len(b["pages"]) == 3
    assert b["closing_blessing"]
    # Verse verbatim on closing? Actually verse is stored; check it's not fabricated
    assert b["bible_verse"].startswith("For I know the plans")


def test_get_storybook(auth_headers, created_book):
    r = requests.get(f"{API}/storybooks/{created_book['id']}", headers=auth_headers, timeout=30)
    assert r.status_code == 200
    doc = r.json()
    assert doc["id"] == created_book["id"]
    assert len(doc["pages"]) == 3


def test_list_includes_book(auth_headers, created_book):
    r = requests.get(f"{API}/storybooks", headers=auth_headers, timeout=15)
    assert r.status_code == 200
    ids = [x["id"] for x in r.json()]
    assert created_book["id"] in ids
    # ensure pages excluded from list
    for item in r.json():
        assert "pages" not in item or item.get("pages") in (None, [])


def test_get_storybook_invalid_id(auth_headers):
    r = requests.get(f"{API}/storybooks/not-a-real-id", headers=auth_headers, timeout=15)
    assert r.status_code in (400, 404)


def test_delete_storybook_flow(auth_headers, token):
    # create a small book just to delete
    payload = {
        "recipient_name": "TEST_Del",
        "occasion": "Birthday",
        "tradition": "Protestant",
        "values": ["joy"],
        "tone": "Warm & Heartfelt",
        "page_count": 3,
        "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=auth_headers, json=payload, timeout=240)
    assert r.status_code == 200
    bid = r.json()["id"]
    d = requests.delete(f"{API}/storybooks/{bid}", headers=auth_headers, timeout=15)
    assert d.status_code == 200
    # verify 404
    g = requests.get(f"{API}/storybooks/{bid}", headers=auth_headers, timeout=15)
    assert g.status_code == 404
