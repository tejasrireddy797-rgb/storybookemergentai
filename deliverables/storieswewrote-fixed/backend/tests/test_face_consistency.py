"""End-to-end test: verify face-consistency fix for storybook generation.

Registers a fresh account, uploads a real portrait, creates a storybook,
polls until generation completes (or times out), then saves the cover + a
couple of interior pages to /tmp for visual inspection.
"""
import base64
import os
import time
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://my-landing-6--4fqimewe.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
PORTRAIT_PATH = "/tmp/face_test/portrait.jpg"
OUT_DIR = "/tmp/face_test"


@pytest.fixture(scope="module")
def session_and_token():
    s = requests.Session()
    email = f"TEST_face_{uuid.uuid4().hex[:10]}@storieswewrote.com"
    r = s.post(f"{API}/auth/register", json={
        "name": "TEST Face Consistency",
        "email": email,
        "password": "TestPass123!",
    }, timeout=30)
    assert r.status_code in (200, 201), f"register failed: {r.status_code} {r.text}"
    data = r.json()
    token = data.get("token")
    assert token, f"no token in register response: {data}"
    s.headers.update({"Authorization": f"Bearer {token}"})
    return s, email


def test_01_upload_photo(session_and_token):
    s, _ = session_and_token
    assert os.path.exists(PORTRAIT_PATH), "portrait file missing"
    with open(PORTRAIT_PATH, "rb") as f:
        r = s.post(f"{API}/photos",
                   files={"file": ("portrait.jpg", f, "image/jpeg")},
                   timeout=60)
    assert r.status_code in (200, 201), f"photo upload failed: {r.status_code} {r.text}"
    pid = r.json().get("id")
    assert pid, f"no photo id in response: {r.json()}"
    # Stash on module
    pytest.photo_id = pid
    print(f"\n[uploaded photo_id={pid}]")


def test_02_create_storybook(session_and_token):
    s, _ = session_and_token
    pid = getattr(pytest, "photo_id", None)
    assert pid, "no photo_id from prior test"
    payload = {
        "recipient_name": "Emma",
        "occasion": "a special birthday",
        "tradition": "Christian",
        "values": ["love", "kindness"],
        "tone": "Warm & Heartfelt",
        "relationship": "daughter",
        "details": "She loves gardens and sunshine.",
        "page_count": 20,
        "art_style": "Soft Watercolor",
        "photo_ids": [pid],
        "photo_notes": "Portrait of Emma",
        "photo_metadata": [
            {"photo_id": pid, "person_name": "Emma", "role": "daughter",
             "description": "young woman, warm smile"}
        ],
        "photo_consent": True,
        "front_cover_photo_id": pid,
        "back_cover_photo_id": pid,
        "back_cover_message": "With love.",
    }
    r = s.post(f"{API}/storybooks", json=payload, timeout=60)
    assert r.status_code in (200, 201, 202), f"create storybook failed: {r.status_code} {r.text}"
    data = r.json()
    book_id = data.get("id") or data.get("_id")
    assert book_id, f"no book id: {data}"
    pytest.book_id = book_id
    print(f"\n[created book_id={book_id} status={data.get('status')}]")


def test_03_poll_until_done(session_and_token):
    s, _ = session_and_token
    book_id = getattr(pytest, "book_id", None)
    assert book_id
    deadline = time.time() + 480  # 8 minutes
    last_status = ""
    final = None
    while time.time() < deadline:
        r = s.get(f"{API}/storybooks/{book_id}", timeout=30)
        if r.status_code != 200:
            print(f"GET book -> {r.status_code}: {r.text[:200]}")
            time.sleep(5)
            continue
        doc = r.json()
        status = doc.get("status")
        if status != last_status:
            print(f"[status={status} pages={len(doc.get('pages') or [])}]")
            last_status = status
        if status in ("ready", "complete", "preview_ready", "awaiting_payment", "failed", "error"):
            final = doc
            break
        time.sleep(8)
    assert final is not None, f"generation timed out; last_status={last_status}"
    pytest.final_book = final
    print(f"\n[final status={final.get('status')} error={final.get('error')!r}]")
    print(f"[cover_image len={len(final.get('cover_image') or '')}]")
    pages = final.get("pages") or []
    print(f"[pages={len(pages)} with_image={sum(1 for p in pages if p.get('image_base64'))}]")


def test_04_inspect_and_save_images(session_and_token):
    final = getattr(pytest, "final_book", None)
    assert final, "no final book"
    cover = final.get("cover_image") or ""
    pages = final.get("pages") or []

    def save(data_url_or_b64: str, path: str) -> int:
        if not data_url_or_b64:
            return 0
        s = data_url_or_b64
        if s.startswith("data:"):
            s = s.split(",", 1)[1]
        try:
            raw = base64.b64decode(s, validate=False)
        except Exception as e:
            print(f"decode failed for {path}: {e}")
            return 0
        with open(path, "wb") as f:
            f.write(raw)
        return len(raw)

    cover_bytes = save(cover, f"{OUT_DIR}/cover.jpg")
    print(f"\n[saved cover: {cover_bytes} bytes]")

    saved_pages = []
    for p in pages:
        img = p.get("image_base64") or ""
        if img:
            n = p.get("page_number")
            b = save(img, f"{OUT_DIR}/page_{n:02d}.jpg")
            saved_pages.append((n, b))
    print(f"[saved {len(saved_pages)} page images: {saved_pages[:5]}...]")

    # Assertions
    assert cover_bytes > 1000, "cover image missing or tiny"
    assert len(saved_pages) >= 2, f"expected at least 2 page images, got {len(saved_pages)}"
    assert all(b > 1000 for _, b in saved_pages), "some page images too small"


def test_99_cleanup(session_and_token):
    s, _ = session_and_token
    book_id = getattr(pytest, "book_id", None)
    if book_id:
        r = s.delete(f"{API}/storybooks/{book_id}", timeout=30)
        print(f"\n[cleanup book {book_id} -> {r.status_code}]")
