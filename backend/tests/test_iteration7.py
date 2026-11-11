"""Iteration 7 — illustration review / regenerate flagged page tests.

Rules from review_request:
- Max ONE real regenerate call across the whole run.
- Seeded book id: 6aa5dd830c56fbae17bec2f1 (owner mary, ready, needs_review=True).
- Public share token: MbuBCkBji7Rt54en9MozeXIq.
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "admin@storybook.faith", "password": "Grace123!"}
USER = {"email": "mary@example.com", "password": "Blessed123!"}
BOOK_ID = "6aa5dd830c56fbae17bec2f1"
SHARE_TOKEN = "MbuBCkBji7Rt54en9MozeXIq"


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds, timeout=15)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def admin_h():
    return {"Authorization": f"Bearer {_login(ADMIN)}"}


@pytest.fixture(scope="module")
def user_h():
    return {"Authorization": f"Bearer {_login(USER)}"}


# ---------- Seed check: flagged endpoint ----------
class TestFlaggedList:
    def test_flagged_contains_seed_book(self, admin_h):
        r = requests.get(f"{API}/admin/flagged", headers=admin_h, timeout=20)
        assert r.status_code == 200
        items = r.json()
        match = [b for b in items if b.get("id") == BOOK_ID]
        assert match, f"seed book {BOOK_ID} not in flagged list"
        b = match[0]
        assert b.get("status") == "ready"
        assert b.get("needs_review") is True
        assert "0" in b.get("flagged_images", {}), f"missing flagged_images key '0': {list(b.get('flagged_images',{}).keys())}"
        assert b["flagged_images"]["0"].startswith("data:image/jpeg")
        # pages must not carry image_base64
        for p in b.get("pages", []):
            assert "image_base64" not in p, "pages[].image_base64 should be stripped"

    def test_stats_flagged_ge_1(self, admin_h):
        r = requests.get(f"{API}/admin/stats", headers=admin_h, timeout=15)
        assert r.status_code == 200
        assert r.json().get("flagged", 0) >= 1


# ---------- Auth matrix for regenerate ----------
class TestRegenerateAuth:
    def test_regenerate_unauth_401(self):
        r = requests.post(f"{API}/admin/flagged/{BOOK_ID}/regenerate/0", timeout=15)
        assert r.status_code == 401

    def test_regenerate_forbidden_as_user(self, user_h):
        r = requests.post(f"{API}/admin/flagged/{BOOK_ID}/regenerate/0", headers=user_h, timeout=15)
        assert r.status_code == 403

    def test_regenerate_invalid_page_index(self, admin_h):
        r = requests.post(f"{API}/admin/flagged/{BOOK_ID}/regenerate/99", headers=admin_h, timeout=15)
        assert r.status_code == 400

    def test_regenerate_missing_book_404(self, admin_h):
        # valid ObjectId shape, not present
        r = requests.post(f"{API}/admin/flagged/000000000000000000000000/regenerate/0", headers=admin_h, timeout=15)
        assert r.status_code == 404


# ---------- Public share strip ----------
class TestPublicShare:
    def test_shared_strips_review_fields(self):
        r = requests.get(f"{API}/shared/{SHARE_TOKEN}", timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        for k in ("review_flags", "needs_review", "cover_prompt"):
            assert k not in data, f"public share must not expose {k}"


# ---------- Regression ----------
class TestRegression:
    def test_pricing_public(self):
        r = requests.get(f"{API}/pricing", timeout=15)
        assert r.status_code == 200

    def test_get_storybook_as_owner(self, user_h):
        r = requests.get(f"{API}/storybooks/{BOOK_ID}", headers=user_h, timeout=15)
        assert r.status_code == 200
        assert r.json().get("id") == BOOK_ID

    def test_admin_messages_orders(self, admin_h):
        assert requests.get(f"{API}/admin/messages", headers=admin_h, timeout=15).status_code == 200
        assert requests.get(f"{API}/admin/orders", headers=admin_h, timeout=15).status_code == 200
