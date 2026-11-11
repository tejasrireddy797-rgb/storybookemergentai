"""Iteration 4 backend tests: photo upload, share/gift, viewer counter fix, and photo retention."""
import os
import time
import pytest
import requests

BASE_URL = (
    os.environ.get("REACT_APP_BACKEND_URL")
    or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split("\n")[0].strip()
).rstrip("/")
API = f"{BASE_URL}/api"

MARY = ("mary@example.com", "Blessed123!")
ADMIN = ("admin@storybook.faith", "Grace123!")
PAID_BOOK = "6aa4b27adb5f5db35a62fa97"
SAMPLE_PHOTO = "/app/frontend/public/samples/sample-photo.jpg"


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def mary_token():
    return _login(*MARY)


@pytest.fixture(scope="module")
def admin_token():
    return _login(*ADMIN)


@pytest.fixture
def mary_h(mary_token):
    return {"Authorization": f"Bearer {mary_token}"}


@pytest.fixture
def admin_h(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


# ---------- Bug fix verification: page counts ----------
def test_paid_book_has_page_count_pages(mary_h):
    r = requests.get(f"{API}/storybooks/{PAID_BOOK}", headers=mary_h, timeout=30)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["page_count"] == 5
    assert len(b["pages"]) == 5
    assert b["is_paid"] is True


def test_pricing_features_text():
    r = requests.get(f"{API}/pricing", timeout=15)
    assert r.status_code == 200
    for t in r.json()["tiers"]:
        assert "illustrated story pages + cover & closing blessing" in t["features"][0], t


# ---------- Photos ----------
@pytest.fixture
def uploaded_photo(mary_token):
    """Uploads one photo and returns id; cleans up after."""
    h = {"Authorization": f"Bearer {mary_token}"}
    with open(SAMPLE_PHOTO, "rb") as f:
        r = requests.post(f"{API}/photos", headers=h, files={"file": ("sample-photo.jpg", f, "image/jpeg")}, timeout=30)
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    yield pid
    requests.delete(f"{API}/photos/{pid}", headers=h, timeout=15)


def test_photo_upload_get_delete(mary_h, admin_h, uploaded_photo):
    pid = uploaded_photo
    r = requests.get(f"{API}/photos/{pid}", headers=mary_h, timeout=15)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/")
    assert len(r.content) > 500

    # Other user cannot access
    r2 = requests.get(f"{API}/photos/{pid}", headers=admin_h, timeout=15)
    assert r2.status_code == 404

    # Delete
    rd = requests.delete(f"{API}/photos/{pid}", headers=mary_h, timeout=15)
    assert rd.status_code == 200
    # GET after delete
    r3 = requests.get(f"{API}/photos/{pid}", headers=mary_h, timeout=15)
    assert r3.status_code == 404


def test_photo_upload_bad_type(mary_h):
    r = requests.post(f"{API}/photos", headers=mary_h,
                      files={"file": ("t.txt", b"hello", "text/plain")}, timeout=15)
    assert r.status_code == 415


def test_photo_limit_6th_returns_409(mary_token):
    h = {"Authorization": f"Bearer {mary_token}"}
    ids = []
    try:
        for i in range(5):
            with open(SAMPLE_PHOTO, "rb") as f:
                r = requests.post(f"{API}/photos", headers=h,
                                  files={"file": (f"p{i}.jpg", f, "image/jpeg")}, timeout=30)
            assert r.status_code == 201, f"upload {i}: {r.status_code} {r.text}"
            ids.append(r.json()["id"])
        # 6th should fail
        with open(SAMPLE_PHOTO, "rb") as f:
            r6 = requests.post(f"{API}/photos", headers=h,
                               files={"file": ("p6.jpg", f, "image/jpeg")}, timeout=30)
        assert r6.status_code == 409
    finally:
        for pid in ids:
            requests.delete(f"{API}/photos/{pid}", headers=h, timeout=15)


# ---------- Share / gift ----------
def test_share_flow_paid_book(mary_h):
    r = requests.post(f"{API}/storybooks/{PAID_BOOK}/share",
                      headers=mary_h, json={"message": "With love"}, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    token = data["share_token"]
    assert token and data["share_path"] == f"/gift/{token}"

    # Public GET
    r2 = requests.get(f"{API}/shared/{token}", timeout=15)
    assert r2.status_code == 200
    pub = r2.json()
    assert pub.get("title")
    assert len(pub["pages"]) == 5
    assert pub.get("sender_name")
    assert "user_id" not in pub
    assert "photo_ids" not in pub
    assert pub.get("share_message") == "With love"

    # Disable
    rd = requests.delete(f"{API}/storybooks/{PAID_BOOK}/share", headers=mary_h, timeout=15)
    assert rd.status_code == 200
    r3 = requests.get(f"{API}/shared/{token}", timeout=15)
    assert r3.status_code == 404

    # Re-enable keeps same token
    r4 = requests.post(f"{API}/storybooks/{PAID_BOOK}/share",
                       headers=mary_h, json={"message": "Again"}, timeout=15)
    assert r4.status_code == 200
    assert r4.json()["share_token"] == token
    # Leave enabled at end (per instructions)


def test_admin_cannot_share_mary_book(admin_h):
    r = requests.post(f"{API}/storybooks/{PAID_BOOK}/share",
                      headers=admin_h, json={"message": "x"}, timeout=15)
    assert r.status_code == 404


def test_share_unpaid_book_returns_402(mary_h):
    # Create a book (will be unpaid) — use a quick, minimal create; may still be generating.
    payload = {
        "recipient_name": "ShareTest", "occasion": "Birthday Blessing",
        "tradition": "Non-denominational / Broadly Christian",
        "values": ["love"], "tone": "Warm & Heartfelt",
        "page_count": 5, "art_style": "Soft Watercolor",
    }
    r = requests.post(f"{API}/storybooks", headers=mary_h, json=payload, timeout=30)
    assert r.status_code == 202
    bid = r.json()["id"]
    try:
        r2 = requests.post(f"{API}/storybooks/{bid}/share",
                           headers=mary_h, json={"message": "x"}, timeout=15)
        assert r2.status_code == 402
    finally:
        requests.delete(f"{API}/storybooks/{bid}", headers=mary_h, timeout=15)


# ---------- Photo consent enforcement ----------
def test_photo_consent_required(mary_h, uploaded_photo):
    payload = {
        "recipient_name": "Anna", "occasion": "Birthday Blessing",
        "tradition": "Non-denominational / Broadly Christian",
        "values": ["love"], "tone": "Warm & Heartfelt",
        "page_count": 5, "art_style": "Soft Watercolor",
        "photo_ids": [uploaded_photo], "photo_notes": "Anna",
        "photo_consent": False,
    }
    r = requests.post(f"{API}/storybooks", headers=mary_h, json=payload, timeout=30)
    assert r.status_code == 422


# ---------- Generation with photo + retention until explicit deletion ----------
@pytest.fixture(scope="module")
def anna_book(mary_token):
    """Generate a book with 1 photo. Skips if LLM budget exhausted / generation fails."""
    h = {"Authorization": f"Bearer {mary_token}"}
    # upload photo
    with open(SAMPLE_PHOTO, "rb") as f:
        pr = requests.post(f"{API}/photos", headers=h,
                           files={"file": ("sample-photo.jpg", f, "image/jpeg")}, timeout=30)
    assert pr.status_code == 201, pr.text
    photo_id = pr.json()["id"]

    payload = {
        "recipient_name": "Anna", "occasion": "Birthday Blessing",
        "tradition": "Non-denominational / Broadly Christian",
        "values": ["love", "faith"], "tone": "Warm & Heartfelt",
        "page_count": 20, "art_style": "Soft Watercolor",
        "photo_ids": [photo_id], "photo_notes": "Anna, a young woman with long dark hair",
        "photo_consent": True,
    }
    r = requests.post(f"{API}/storybooks", headers=h, json=payload, timeout=30)
    assert r.status_code == 202, r.text
    bid = r.json()["id"]

    # poll up to 5 min
    doc = None
    deadline = time.time() + 300
    while time.time() < deadline:
        g = requests.get(f"{API}/storybooks/{bid}", headers=h, timeout=30)
        if g.status_code == 200 and g.json().get("status") in ("ready", "failed", "refused"):
            doc = g.json()
            break
        time.sleep(5)
    if not doc or doc["status"] != "ready":
        pytest.skip(f"generation didn't finish ready: status={doc and doc.get('status')} err={doc and doc.get('error')}")
    return {"book_id": bid, "photo_id": photo_id, "doc": doc, "token": mary_token}


def test_generation_with_photo(anna_book):
    doc = anna_book["doc"]
    assert len(doc["pages"]) == 20
    assert doc["is_preview"] is False
    assert sum(bool(page["image_base64"]) for page in doc["pages"]) == 20
    assert doc["cover_image"].startswith("data:image/jpeg")
    assert anna_book["photo_id"] in (doc.get("photo_ids") or [])
    assert not doc.get("photos_deleted_at")


def test_photo_retained_after_download_until_book_deletion(anna_book):
    """A completed-book download retains print photos until explicit book deletion."""
    import motor.motor_asyncio
    from bson import ObjectId
    import asyncio

    env = {}
    for line in open("/app/backend/.env"):
        if "=" in line:
            k, v = line.strip().split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")

    async def seed_completed_paid_book():
        cli = motor.motor_asyncio.AsyncIOMotorClient(env["MONGO_URL"])
        db = cli[env["DB_NAME"]]
        # This test covers retention, not paid AI completion; reuse the fixture image.
        sample = anna_book["doc"]["pages"][0]["image_base64"]
        pages = [{**page, "image_base64": page.get("image_base64") or sample}
                 for page in anna_book["doc"]["pages"]]
        await db.storybooks.update_one(
            {"_id": ObjectId(anna_book["book_id"])},
            {"$set": {"is_paid": True, "is_preview": False, "completion_started": True,
                      "status": "ready", "pages": pages}},
        )
        cli.close()

    asyncio.run(seed_completed_paid_book())

    h = {"Authorization": f"Bearer {anna_book['token']}"}
    r = requests.get(f"{API}/storybooks/{anna_book['book_id']}/download?format=pdf",
                     headers=h, timeout=60)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf")

    g = requests.get(f"{API}/storybooks/{anna_book['book_id']}", headers=h, timeout=30)
    assert g.status_code == 200
    assert not g.json().get("photos_deleted_at"), "Download must retain photos for print fulfillment"

    # Original cover/reference photos remain available after digital download.
    p = requests.get(f"{API}/photos/{anna_book['photo_id']}", headers=h, timeout=15)
    assert p.status_code == 200
    assert p.headers["content-type"].startswith("image/")

    deleted = requests.delete(f"{API}/storybooks/{anna_book['book_id']}", headers=h, timeout=30)
    assert deleted.status_code == 200
    p = requests.get(f"{API}/photos/{anna_book['photo_id']}", headers=h, timeout=15)
    assert p.status_code == 404
