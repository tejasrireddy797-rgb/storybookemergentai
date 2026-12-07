"""Backend auth flow tests: register, login, /auth/me, invalid cases."""
import os
import time
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://my-landing-6--4fqimewe.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

DEMO_EMAIL = "demo@storieswewrote.com"
DEMO_PASS = "DemoPass123!"


def _unique_email():
    # backend lowercases emails
    return f"test_user_{int(time.time()*1000)}@example.com"


def test_login_demo_user_success():
    r = requests.post(f"{API}/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PASS}, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "token" in data and isinstance(data["token"], str) and len(data["token"]) > 10
    assert data["user"]["email"] == DEMO_EMAIL


def test_login_wrong_password_rejected():
    r = requests.post(f"{API}/auth/login", json={"email": DEMO_EMAIL, "password": "WrongPass!!!"}, timeout=15)
    assert r.status_code in (400, 401, 403), r.text
    body = r.json() if r.headers.get("content-type","").startswith("application/json") else {}
    assert "detail" in body or "message" in body or "error" in body


def test_register_new_user_and_me():
    email = _unique_email()
    payload = {"name": "TEST_User", "email": email, "password": "Password123!"}
    r = requests.post(f"{API}/auth/register", json=payload, timeout=15)
    assert r.status_code in (200, 201), r.text
    data = r.json()
    assert "token" in data
    assert data["user"]["email"] == email
    token = data["token"]

    # token is valid - call /auth/me
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"}, timeout=15)
    assert me.status_code == 200, me.text
    me_user = me.json().get("user") or me.json()
    assert me_user["email"] == email


def test_register_duplicate_email_rejected():
    email = _unique_email()
    p = {"name": "TEST_Dup", "email": email, "password": "Password123!"}
    r1 = requests.post(f"{API}/auth/register", json=p, timeout=15)
    assert r1.status_code in (200, 201), r1.text
    r2 = requests.post(f"{API}/auth/register", json=p, timeout=15)
    assert r2.status_code in (400, 409, 422), f"expected failure for duplicate, got {r2.status_code}: {r2.text}"
    # friendly message (not a raw 500)
    assert r2.status_code != 500


def test_login_after_register():
    email = _unique_email()
    pw = "Password123!"
    r = requests.post(f"{API}/auth/register", json={"name": "TEST_Flow", "email": email, "password": pw}, timeout=15)
    assert r.status_code in (200, 201)
    r2 = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=15)
    assert r2.status_code == 200
    assert r2.json()["user"]["email"] == email
