import asyncio
import base64
from copy import deepcopy
import io
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image
from bson import ObjectId

import admin
import image_assets
import pdf_service
import resource_limits
import server
import storage
import story_service
from test_preview_lifecycle_unit import BOOK_ID, USER_ID, Collection, fake_db, matches, preview, story_input


def png():
    output = io.BytesIO()
    Image.new("RGB", (32, 32), "blue").save(output, "PNG")
    return output.getvalue()


def data_url():
    return "data:image/png;base64," + base64.b64encode(png()).decode()


class ProjectedCollection(Collection):
    def __init__(self, *docs):
        super().__init__(*docs)
        self.projections = []

    def project(self, doc, projection):
        self.projections.append(deepcopy(projection))
        if not projection or doc is None:
            return doc
        if any(value for value in projection.values()):
            result = {"_id": doc["_id"]}
            for key, value in projection.items():
                if key not in doc:
                    continue
                if isinstance(value, dict):
                    offset, count = value["$slice"]
                    result[key] = doc[key][offset:offset + count]
                else:
                    result[key] = doc[key]
            return result
        result = deepcopy(doc)
        for key in projection:
            result.pop(key, None)
        return result

    async def find_one(self, query, projection=None):
        return self.project(await super().find_one(query), projection)

    def find(self, query, projection=None):
        docs = [self.project(deepcopy(doc), projection) for doc in self.docs if matches(doc, query)]

        class Cursor:
            def sort(self, *_args):
                return self

            def skip(self, offset):
                del docs[:offset]
                return self

            def limit(self, limit):
                del docs[limit:]
                return self

            def __aiter__(self):
                async def iterate():
                    for doc in docs:
                        yield doc
                return iterate()
        return Cursor()


def test_global_slots_bound_concurrent_workers_and_reject_stale_release(monkeypatch):
    db = fake_db()
    monkeypatch.setitem(resource_limits.LIMITS, "generation", 2)

    async def run():
        leases = await asyncio.gather(*[resource_limits.acquire(db, "generation") for _ in range(12)])
        held = [lease for lease in leases if lease]
        assert len(held) == 2
        first = held[0]
        await db.resource_slots.update_one(first, {"$set": {"until": ""}})
        replacement = await resource_limits.acquire(db, "generation")
        assert replacement["token"] != first["token"]
        assert not await resource_limits.renew(db, first)
        await resource_limits.release(db, first)
        assert await resource_limits.acquire(db, "generation") is None
        await resource_limits.release(db, replacement)
        assert await resource_limits.acquire(db, "generation")
    asyncio.run(run())


def test_cancelled_blocking_work_holds_budget_until_thread_exits():
    db = fake_db()
    entered, finish = threading.Event(), threading.Event()

    def slow():
        entered.set()
        finish.wait(2)

    async def worker():
        async with resource_limits.budget(db, "pdf"):
            await resource_limits.run_blocking(slow)

    async def run():
        task = asyncio.create_task(worker())
        try:
            while not entered.is_set():
                await asyncio.sleep(0.001)
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
            assert await resource_limits.acquire(db, "pdf") is None
        finally:
            finish.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert await resource_limits.acquire(db, "pdf")
    asyncio.run(run())


def test_full_admission_rejects_before_daily_quota(monkeypatch):
    db = fake_db()
    monkeypatch.setattr(server, "db", db)

    async def run():
        for _ in range(resource_limits.LIMITS["admission"]):
            assert await resource_limits.acquire(db, "admission")
        with pytest.raises(HTTPException) as exc:
            await server.create_storybook(story_input(), current={"_id": USER_ID})
        assert exc.value.status_code == 429
        assert not db.storybooks.docs
        assert not db.users.docs[0].get("preview_quota_claims")
    asyncio.run(run())


def test_new_durable_generation_checkpoints_external_images_and_releases_slots(monkeypatch):
    book = preview(status="generating", is_preview=False, pages=[])
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    uploaded = {}

    def put(path, raw, ctype):
        assert len(raw) < storage.MAX_OBJECT_BYTES
        uploaded[path] = raw
        return {"path": path}

    async def text(_body):
        return {"allowed": True, "title": "A durable story", "pages": [{"text": "Grace smiled."}]}

    async def image(*_args):
        return data_url()

    async def review(_image):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(image_assets, "put_object", put)
    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)

    async def run():
        admission = await resource_limits.acquire(db, "admission")
        await db.storybooks.update_one({"_id": BOOK_ID}, {"$set": {
            "generation_state": "queued", "generation_admission": admission,
        }})
        await server.recover_new_generations()
        await asyncio.gather(*list(server._bg_tasks))
        result = db.storybooks.docs[0]
        assert result["status"] == "ready"
        assert len(result["pages"]) == len(uploaded) == 20
        assert all(page["image_base64"].startswith("asset:") and page["image_reviewed"] for page in result["pages"])
        assert not any("base64," in str(update) for _, update in db.storybooks.updates)
        assert not result.get("generation_state")
        assert not result.get("completion_token")
        assert all(not slot["token"] for slot in db.resource_slots.docs)
        response = await server.get_storybook(str(BOOK_ID), current={"_id": USER_ID})
        assert response["pages"][0]["image_base64"] == f"/api/storybooks/{BOOK_ID}/assets/1"
    asyncio.run(run())


def test_resume_checkpoint_does_not_rewrite_story_or_regenerate_completed_pages(monkeypatch):
    book = preview(is_preview=False, text_checkpoint=True)
    book["pages"][0].update({"image_base64": "asset:private/page.jpg", "image_reviewed": True})
    calls = []

    async def forbidden(*_args):
        raise AssertionError("Checkpointed text must not be generated again")

    async def image(prompt, *_args):
        calls.append(prompt)
        return "image"

    async def review(_image):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", forbidden)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    result = asyncio.run(story_service.generate_storybook(story_input(), preview_only=True, resume_book=book))
    assert len(calls) == 19
    assert result["pages"][0]["image_base64"] == "asset:private/page.jpg"
    assert [p["text"] for p in result["pages"]] == [p["text"] for p in book["pages"]]


def test_paid_recovery_shares_active_capacity_with_new_jobs(monkeypatch):
    db = fake_db(preview(is_paid=True))
    monkeypatch.setattr(server, "db", db)

    async def run():
        active = await resource_limits.acquire(db, "generation")
        assert active
        assert await server.schedule_paid_completion(BOOK_ID) is None
        assert db.storybooks.docs[0]["status"] == "ready"
        assert not db.storybooks.docs[0].get("completion_token")
    asyncio.run(run())


def test_waiting_queue_leases_are_renewed_before_orphan_backlog(monkeypatch):
    db = fake_db()
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setitem(resource_limits.LIMITS, "admission", 25)

    async def run():
        assert await resource_limits.acquire(db, "generation")
        leases = [await resource_limits.acquire(db, "admission") for _ in range(25)]
        short_expiry = (datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat()
        for lease in leases:
            await db.resource_slots.update_one(lease, {"$set": {"until": short_expiry}})
        orphans = [preview(_id=ObjectId(), status="generating", generation_state="queued") for _ in range(30)]
        waiting = [preview(_id=ObjectId(), status="generating", generation_state="queued",
                           generation_admission=lease) for lease in leases]
        db.storybooks = Collection(*orphans, *waiting)
        await server.recover_new_generations()
        for slot in db.resource_slots.docs:
            if slot["_id"].startswith("admission:"):
                assert slot["until"] > short_expiry
        assert all(book["generation_admission"] in leases for book in db.storybooks.docs[30:])
    asyncio.run(run())


def test_generation_cancellation_releases_active_and_admission_slots(monkeypatch):
    db = fake_db()
    monkeypatch.setattr(server, "db", db)
    entered = asyncio.Event()

    async def generate(*_args, **_kwargs):
        entered.set()
        await asyncio.Event().wait()
    monkeypatch.setattr(server, "_run_generation", generate)

    async def run():
        active = await resource_limits.acquire(db, "generation")
        admission = await resource_limits.acquire(db, "admission")
        task = asyncio.create_task(server._run_new_generation(preview(), "worker", active, admission))
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert all(not slot["token"] for slot in db.resource_slots.docs)
    asyncio.run(run())


@pytest.mark.parametrize("declared", [False, True])
def test_body_limit_rejects_declared_and_chunked_before_full_read(declared):
    consumed = []

    async def endpoint(scope, receive, send):
        while True:
            message = await receive()
            consumed.append(len(message.get("body", b"")))
            if not message.get("more_body"):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    application = resource_limits.BodyLimitMiddleware(endpoint)

    async def chunks():
        for _ in range(20):
            yield b"x" * (64 * 1024)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application), base_url="http://test") as client:
            response = await client.post("/api/contact", content=chunks(),
                                         headers={"content-length": "999999"} if declared else {})
        assert response.status_code == 413
        assert sum(consumed) <= 256 * 1024
        assert not consumed if declared else len(consumed) == 4
    asyncio.run(run())


def test_upload_endpoint_reads_only_max_plus_one(monkeypatch):
    reads = []

    class File:
        content_type = "image/png"

        async def read(self, size):
            reads.append(size)
            return b"x" * size

    with pytest.raises(HTTPException) as exc:
        asyncio.run(server._upload_photo(File(), {"_id": USER_ID}))
    assert exc.value.status_code == 413
    assert reads == [server.MAX_PHOTO_BYTES + 1]


def test_upload_admission_precedes_multipart_consumption(monkeypatch):
    import database
    db = fake_db()
    monkeypatch.setattr(database, "db", db)
    monkeypatch.setitem(resource_limits.LIMITS, "upload", 1)
    reached = []

    async def endpoint(scope, receive, send):
        reached.append(True)
        await receive()

    async def run():
        assert await resource_limits.acquire(db, "upload")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=resource_limits.BodyLimitMiddleware(endpoint)),
                                     base_url="http://test") as client:
            response = await client.post("/api/photos", content=b"multipart bytes")
        assert response.status_code == 429
        assert not reached
    asyncio.run(run())


def test_real_app_rejects_chunked_json_at_ingress(monkeypatch):
    monkeypatch.setattr(server.app.state, "database_available", True)

    async def chunks():
        for _ in range(8):
            yield b"x" * (64 * 1024)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://test") as client:
            response = await client.post("/api/contact", content=chunks(), headers={"content-type": "application/json"})
        assert response.status_code == 413
    asyncio.run(run())


def test_pixel_limit_is_checked_before_rgb_conversion(monkeypatch):
    events = []

    class Oversized:
        width = 20000
        height = 20000

        def close(self):
            events.append("closed")

        def convert(self, *_args):
            events.append("converted")
            raise AssertionError("Must not convert oversized images")

    monkeypatch.setattr(image_assets.Image, "open", lambda _source: Oversized())
    with pytest.raises(ValueError, match="pixel limit"):
        server._shrink_photo(b"small-compressed-payload")
    assert events == ["closed"]


@pytest.mark.parametrize("content_length", ["9999", "0"])
def test_streamed_storage_fetch_caps_bytes_and_closes_response(content_length):
    class Response:
        headers = {"Content-Length": content_length}
        closed = False
        consumed = 0

        def raise_for_status(self):
            pass

        def iter_content(self, _size):
            for _ in range(10):
                self.consumed += 1
                yield b"x" * 64

        def close(self):
            self.closed = True

    response = Response()
    with pytest.raises(ValueError, match="byte limit"):
        storage.read_capped_response(response, 100)
    assert response.closed
    assert response.consumed <= 2


def test_status_projection_and_lists_never_materialize_cover_payloads(monkeypatch):
    db = fake_db()
    db.storybooks = ProjectedCollection(*[
        preview(title=str(index), cover_image="huge-cover", back_cover_image="huge-back")
        for index in range(5)
    ])
    monkeypatch.setattr(server, "db", db)

    async def run():
        status = await server.storybook_status(str(BOOK_ID), current={"_id": USER_ID})
        assert set(status) == {"id", "status", "is_paid", "is_preview", "error", "page_count", "recipient_name"}
        assert status["page_count"] == 20 and status["recipient_name"] == "Grace"
        assert db.storybooks.projections[-1] == {
            "status": 1, "is_paid": 1, "is_preview": 1, "error": 1, "page_count": 1, "recipient_name": 1,
        }
        items = await server.list_storybooks(current={"_id": USER_ID}, limit=2, offset=2)
        assert [item["title"] for item in items] == ["2", "3"]
        assert all("cover_image" not in item and "back_cover_image" not in item and "pages" not in item for item in items)
    asyncio.run(run())


def test_legacy_reader_images_are_private_urls_without_rewriting_mongo(monkeypatch):
    book = preview(is_preview=False, cover_image=data_url(), back_cover_image=data_url())
    for page in book["pages"]:
        page["image_base64"] = data_url()
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    result = asyncio.run(server.get_storybook(str(BOOK_ID), current={"_id": USER_ID}))
    assert "base64," not in str(result)
    assert result["cover_image"] == f"/api/storybooks/{BOOK_ID}/assets/cover"
    assert result["pages"][19]["image_base64"] == f"/api/storybooks/{BOOK_ID}/assets/20"
    assert db.storybooks.docs[0] == book


@pytest.mark.parametrize("resource, action", [("upload", "get_storybook"), ("pdf", "download_storybook")])
def test_reader_and_pdf_admission_precedes_full_legacy_document_fetch(monkeypatch, resource, action):
    db = fake_db()
    db.storybooks = ProjectedCollection(preview(is_paid=True, is_preview=False))
    monkeypatch.setattr(server, "db", db)

    async def run():
        for _ in range(resource_limits.LIMITS[resource]):
            assert await resource_limits.acquire(db, resource)
        with pytest.raises(HTTPException) as exc:
            await getattr(server, action)(str(BOOK_ID), current={"_id": USER_ID})
        assert exc.value.status_code == 429
        assert not db.storybooks.projections
    asyncio.run(run())


@pytest.mark.parametrize("thumbnail", [False, True])
def test_asset_admission_precedes_image_bearing_mongo_projection(monkeypatch, thumbnail):
    db = fake_db()
    db.storybooks = ProjectedCollection(preview())
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(admin, "db", db)

    async def run():
        for _ in range(resource_limits.LIMITS["upload"]):
            assert await resource_limits.acquire(db, "upload")
        with pytest.raises(HTTPException) as exc:
            if thumbnail:
                await admin.flagged_thumbnail(str(BOOK_ID), 1)
            else:
                await server.storybook_asset(str(BOOK_ID), "1", current={"_id": USER_ID})
        assert exc.value.status_code == 429
        assert not db.storybooks.projections
    asyncio.run(run())


def test_asset_authorization_owner_only_and_revocable_gift_capability(monkeypatch):
    book = preview(is_paid=True, is_preview=False, share_enabled=True, share_token="gift",
                   cover_image="asset:private-cover", pages=[{"image_base64": "asset:private-page", "page_number": 1}])
    db = fake_db()
    db.storybooks = ProjectedCollection(book)
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(image_assets, "get_object", lambda path: (png(), "image/png"))

    async def run():
        owner = await server.storybook_asset(str(BOOK_ID), "1", current={"_id": USER_ID})
        assert Path(owner.path).read_bytes() == png()
        await owner.background()
        with pytest.raises(HTTPException) as exc:
            await server.storybook_asset(str(BOOK_ID), "1", current={"_id": BOOK_ID})
        assert exc.value.status_code == 404
        gift = await server.shared_asset("gift", "cover")
        assert Path(gift.path).read_bytes() == png()
        await gift.background()
        assert db.storybooks.projections[-1] == {"cover_image": 1}
        await db.storybooks.update_one({"_id": BOOK_ID}, {"$set": {"share_enabled": False}})
        with pytest.raises(HTTPException):
            await server.shared_asset("gift", "cover")
        with pytest.raises(HTTPException):
            await server.shared_asset("private-cover", "cover")
    asyncio.run(run())


def test_admin_thumbnail_is_compressed_not_full_illustration():
    output = io.BytesIO()
    Image.new("RGB", (1024, 1024), "blue").save(output, "PNG")
    value = "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()
    thumbnail = admin._thumbnail(value)
    with Image.open(io.BytesIO(thumbnail)) as image:
        assert image.size == (240, 240)
        assert image.format == "JPEG"
    assert len(thumbnail) < len(output.getvalue())


@pytest.mark.parametrize("zipped", [False, True])
def test_production_download_uses_file_backed_output_and_lazy_images(zipped):
    directory = pdf_service.output_directory()
    try:
        book = {"title": "Memory bounded", "cover_image": data_url(),
                "pages": [{"page_number": 1, "text": "Grace smiled.", "image_base64": data_url()}]}
        output = pdf_service.build_download_files(book, directory, zipped)
        assert isinstance(output, Path)
        assert output.read_bytes().startswith(b"PK" if zipped else b"%PDF")
        assert (directory / "0.jpg").exists()
    finally:
        pdf_service.remove_output(directory)
    assert not directory.exists()


def test_review_provider_errors_fail_closed_without_customer_content_in_logs(monkeypatch, caplog):
    class Completions:
        async def create(self, **_kwargs):
            raise RuntimeError("private customer story and image payload")
    client = SimpleNamespace(chat=SimpleNamespace(completions=Completions()))
    monkeypatch.setattr(story_service, "_openai_client", lambda: client)
    monkeypatch.setattr(story_service, "_review_database", None)
    result = asyncio.run(story_service.review_image(data_url()))
    assert result["ok"] is False
    assert result["issues"] == ["review unavailable"]
    assert "private customer" not in caplog.text


def test_shared_openai_client_reused_and_closed(monkeypatch):
    import openai
    instances = []

    class Client:
        closed = False

        def __init__(self, **_kwargs):
            instances.append(self)

        async def close(self):
            self.closed = True

    monkeypatch.setattr(openai, "AsyncOpenAI", Client)
    monkeypatch.setattr(story_service, "_shared_client", None)
    first = story_service._openai_client()
    assert story_service._openai_client() is first
    assert len(instances) == 1
    asyncio.run(story_service.close_openai_client())
    assert first.closed and story_service._shared_client is None
