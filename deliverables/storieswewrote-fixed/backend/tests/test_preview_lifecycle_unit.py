import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import httpx
from bson import ObjectId
from fastapi import HTTPException
from pydantic import ValidationError

import payments
import print_orders
import server
import story_service
from models import CreatePrintOrderInput, CreateStoryInput, PreviewEditInput, ShareInput, ShippingAddress, Storybook


BOOK_ID = ObjectId("507f1f77bcf86cd799439011")
USER_ID = ObjectId("507f1f77bcf86cd799439012")
ORDER_ID = ObjectId("507f1f77bcf86cd799439013")
SAMPLE = "data:image/jpeg;base64,sample"


def story_input(**kwargs):
    return CreateStoryInput(recipient_name="Grace", occasion="Birthday", tradition="Christian", **kwargs)


def preview(**kwargs):
    return {
        "_id": BOOK_ID, "user_id": str(USER_ID), "recipient_name": "Grace", "occasion": "Birthday",
        "tradition": "Christian", "title": "Grace's day", "dedication": "For Grace",
        "closing_blessing": "Bless Grace", "back_cover_message": "Love, Grace",
        "status": "ready", "is_paid": False, "is_preview": True, "page_count": 20,
        "generation_input": story_input().model_dump(), "cover_image": "",
        "pages": [{"page_number": i + 1, "text": f"Grace enjoyed page {i + 1}.",
                   "illustration_prompt": f"Grace scene {i + 1}.", "image_base64": SAMPLE if i == 0 else ""}
                  for i in range(20)],
        "review_flags": [], "needs_review": False,
        **kwargs,
    }


def matches(doc, query):
    for key, expected in query.items():
        if key == "$or":
            if not any(matches(doc, clause) for clause in expected):
                return False
            continue
        if key == "$expr":
            recent_claims, limit = expected["$lt"]
            cutoff = recent_claims["$size"]["$filter"]["cond"]["$gt"][1]
            if len([claim for claim in doc.get("preview_quota_claims", []) if claim > cutoff]) >= limit:
                return False
            continue
        actual = doc.get(key)
        if isinstance(expected, dict):
            for op, value in expected.items():
                if op == "$ne" and actual == value:
                    return False
                if op == "$in" and actual not in value:
                    return False
                if op == "$lt" and (actual is None or actual >= value):
                    return False
                if op == "$lte" and (actual is None or actual > value):
                    return False
                if op == "$gt" and (actual is None or actual <= value):
                    return False
        elif actual != expected:
            return False
    return True


class Collection:
    def __init__(self, *docs):
        self.docs = deepcopy(list(docs))
        self.updates = []

    async def find_one(self, query):
        return next((deepcopy(doc) for doc in self.docs if matches(doc, query)), None)

    async def update_one(self, query, update):
        self.updates.append((deepcopy(query), deepcopy(update)))
        for doc in self.docs:
            if matches(doc, query):
                old = deepcopy(doc)
                self.apply_update(doc, update)
                return SimpleNamespace(matched_count=1, modified_count=int(doc != old))
        return SimpleNamespace(matched_count=0, modified_count=0)

    @staticmethod
    def apply_update(doc, update):
        for key, value in update.get("$set", {}).items():
            parts = key.split(".")
            parent = doc
            for part in parts[:-1]:
                parent = parent[int(part)] if isinstance(parent, list) else parent[part]
            parent[parts[-1]] = deepcopy(value)
        for key, increment in update.get("$inc", {}).items():
            doc[key] = doc.get(key, 0) + increment
        for key in update.get("$unset", {}):
            doc.pop(key, None)
        for key, values in update.get("$push", {}).items():
            doc.setdefault(key, []).extend(deepcopy(values["$each"]))

    async def find_one_and_update(self, query, pipeline, return_document=False):
        for doc in self.docs:
            if matches(doc, query):
                old = deepcopy(doc)
                if isinstance(pipeline, list):
                    recent, new_claim = pipeline[0]["$set"]["preview_quota_claims"]["$concatArrays"]
                    cutoff = recent["$filter"]["cond"]["$gt"][1]
                    doc["preview_quota_claims"] = [
                        claim for claim in doc.get("preview_quota_claims", []) if claim > cutoff
                    ] + new_claim
                else:
                    self.apply_update(doc, pipeline)
                return deepcopy(doc) if return_document else old
        return None

    async def count_documents(self, query):
        return sum(matches(doc, query) for doc in self.docs)

    def find(self, query):
        docs = [deepcopy(doc) for doc in self.docs if matches(doc, query)]

        class Cursor:
            def limit(self, count):
                del docs[count:]
                return self

            def __aiter__(self):
                async def iterate():
                    for doc in docs:
                        yield doc
                return iterate()

        return Cursor()

    async def insert_one(self, doc):
        doc = deepcopy(doc)
        doc.setdefault("_id", ObjectId())
        self.docs.append(doc)
        return SimpleNamespace(inserted_id=doc["_id"])

    async def delete_one(self, query):
        for index, doc in enumerate(self.docs):
            if matches(doc, query):
                self.docs.pop(index)
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


def fake_db(book=None):
    return SimpleNamespace(
        storybooks=Collection(book) if book else Collection(), users=Collection({"_id": USER_ID}),
        photos=Collection(), orders=Collection(), payment_transactions=Collection(),
    )


def EditRequest(body):
    return PreviewEditInput.model_validate(body)


def test_free_preview_generates_text_once_and_all_20_images_with_safety_retry(monkeypatch):
    calls = {"text": 0, "images": [], "reviews": []}

    async def text(_body):
        calls["text"] += 1
        return {"allowed": True, "title": "Grace's day", "pages": [{"text": "Grace smiled."}]}

    async def image(prompt, *_args, **_kwargs):
        calls["images"].append(prompt)
        return f"image-{len(calls['images'])}"

    async def review(img, **_kwargs):
        calls["reviews"].append(img)
        return {"ok": img != "image-1", "issues": ["unsafe symbol"] if img == "image-1" else []}

    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    book = asyncio.run(story_service.generate_storybook(story_input(), preview_only=True))
    assert calls["text"] == 1
    assert len(calls["images"]) == 21
    assert calls["reviews"] == [f"image-{i}" for i in range(1, 22)]
    assert story_service.RETRY_EMPHASIS_CHRISTIAN in calls["images"][-1]
    assert book["is_preview"] is False and book["cover_image"] == ""
    assert len(book["pages"]) == 20
    assert book["pages"][0]["image_base64"] == "image-21"
    assert all(p["image_base64"] and p["image_reviewed"] for p in book["pages"])
    assert all(40 <= story_service._count_words(p["text"]) <= 50 for p in book["pages"])
    assert book["review_flags"] == [
        {"page": 1, "issues": ["unsafe symbol"], "regenerated": True, "resolved": True}
    ]


def test_legacy_full_generation_default_remains_compatible(monkeypatch):
    images = []

    async def text(_body):
        return {"allowed": True, "cover_illustration_prompt": "Legacy cover", "pages": [{"text": "Grace smiled."}]}

    async def image(prompt, *_args, **_kwargs):
        images.append(prompt)
        return SAMPLE

    async def review(_image, **_kwargs):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    result = asyncio.run(story_service.generate_storybook(story_input()))
    assert len(images) == 21
    assert result["is_preview"] is False
    assert result["cover_image"] == SAMPLE
    assert all(page["image_base64"] == SAMPLE for page in result["pages"])


def test_initial_generation_is_ready_with_every_page_before_payment(monkeypatch):
    db = fake_db(preview(status="generating", is_preview=False))
    calls = {"text": 0, "images": 0}

    async def text(_body):
        calls["text"] += 1
        return {"allowed": True, "pages": [{"text": "Grace smiled."}]}

    async def image(*_args, **_kwargs):
        calls["images"] += 1
        return SAMPLE

    async def review(_image, **_kwargs):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    asyncio.run(server._run_generation(BOOK_ID, story_input(), str(USER_ID)))
    stored = db.storybooks.docs[0]
    assert calls == {"text": 1, "images": 20}
    assert stored["status"] == "ready"
    assert stored["is_paid"] is False and stored["is_preview"] is False
    assert len(stored["pages"]) == 20
    assert all(page["image_base64"] == SAMPLE and page["image_reviewed"] for page in stored["pages"])
    assert stored["cover_image"] == "" and stored["back_cover_image"] == ""


@pytest.mark.parametrize("preview_only", [False, True])
def test_generated_editable_text_is_bounded_and_unchanged_all_field_save_succeeds(monkeypatch, preview_only):
    async def text(_body):
        return {"allowed": True, "dedication": "For Grace. " + "love " * 100,
                "closing_blessing": "May Grace have peace. " + "blessings " * 100,
                "pages": [{"text": "Grace smiled."}]}

    async def image(*_args, **_kwargs):
        return SAMPLE

    async def review(_image, **_kwargs):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    generated = asyncio.run(story_service.generate_storybook(story_input(), preview_only=preview_only))
    assert 0 < len(generated["dedication"]) <= 300
    assert 0 < len(generated["closing_blessing"]) <= 300
    book = {**preview(), **generated}
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    fields = ("recipient_name", "occasion", "dedication", "closing_blessing", "back_cover_message")
    edits = {field: book[field] for field in fields}
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(edits), current={"_id": USER_ID}))
    assert all(result[field] == book[field] for field in fields)
    assert result["pages"] == generated["pages"]


def test_generation_prompt_requests_editable_text_character_limits():
    prompt = story_service._build_prompt(story_input())
    assert '"dedication": "1-2 sentence dedication addressed to Grace, at most 300 characters"' in prompt
    assert '"closing_blessing": "a short closing blessing or prayer, at most 300 characters' in prompt


def test_name_replacement_keeps_automatically_changed_cover_metadata_within_edit_limits(monkeypatch):
    book = preview(dedication="Grace " * 50, closing_blessing="Grace " * 50, back_cover_message="Grace " * 50)
    monkeypatch.setattr(server, "db", fake_db(book))
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(
        {"recipient_name": "Grace Marie"}), current={"_id": USER_ID}))
    for field in ("dedication", "closing_blessing"):
        assert len(result[field]) <= 300
        assert result[field].startswith("Grace Marie")
    assert result["back_cover_message"] == book["back_cover_message"]


def test_paid_completion_reuses_story_and_sample_and_reviews_remaining_19(monkeypatch):
    book = preview(is_paid=True)
    calls = []

    async def no_text(_body):
        raise AssertionError("Paid completion must never rewrite story text")

    async def image(prompt, *_args, **_kwargs):
        calls.append(prompt)
        return f"image-{len(calls)}"

    async def review(_img, **_kwargs):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", no_text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    result = asyncio.run(story_service.complete_storybook(book, story_input()))
    assert len(calls) == 19
    assert calls == [page["illustration_prompt"] for page in book["pages"][1:]]
    assert result["is_preview"] is False and result["cover_image"] == ""
    assert [p["text"] for p in result["pages"]] == [p["text"] for p in book["pages"]]
    assert result["pages"][0] == book["pages"][0]
    assert all(page["image_base64"] for page in result["pages"])


def test_unpaid_completion_and_remaining_page_retry_are_blocked():
    with pytest.raises(ValueError, match="Paid preview"):
        asyncio.run(story_service.complete_storybook(preview(), story_input()))
    with pytest.raises(ValueError, match="Only the sample"):
        asyncio.run(story_service.regenerate_page_image(preview(), 2))
    with pytest.raises(ValueError, match="Only the sample"):
        asyncio.run(story_service.regenerate_page_image(preview(), 0))


def test_missing_images_check_every_preview_page_but_not_uploaded_photo_covers(monkeypatch):
    book = preview(is_preview=False)
    assert server._missing_image_slots(book) == list(range(2, 21))
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    assert asyncio.run(server._coerce_ready_without_images(book))["status"] == "failed"
    assert db.storybooks.updates
    assert server._missing_image_slots(preview(is_preview=False)) == list(range(2, 21))
    complete = preview(is_preview=False, pages=[{"image_base64": SAMPLE}] * 20)
    assert server._missing_image_slots(complete) == []
    assert server._missing_image_slots({"photo_ids": ["uploaded"], "pages": [{"image_base64": SAMPLE}]}) == []


@pytest.mark.parametrize("is_paid", [False, True])
def test_stale_partial_read_cannot_fail_another_completion_claim(monkeypatch, is_paid):
    book = preview(is_paid=is_paid)
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)

    async def stale_owned_book(_book_id, _current):
        snapshot = deepcopy(book)
        await db.storybooks.update_one({"_id": BOOK_ID}, {"$set": {
            "is_paid": True, "status": "generating", "completion_token": "other-worker",
            "completion_lease_until": (datetime.now(timezone.utc) + timedelta(seconds=90)).isoformat(),
        }})
        return snapshot

    async def claimed_elsewhere(_book_id):
        return None

    monkeypatch.setattr(server, "_owned_book", stale_owned_book)
    monkeypatch.setattr(server, "schedule_paid_completion", claimed_elsewhere)
    asyncio.run(server.get_storybook(str(BOOK_ID), current={"_id": USER_ID}))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "generating"
    assert stored["pages"] == book["pages"]
    assert matches(stored, server._completion_write_query(BOOK_ID, "other-worker"))
    assert len(db.storybooks.updates) == 1


@pytest.mark.parametrize("image, status", [(SAMPLE, "ready"), ("", "failed")])
def test_legacy_unpaid_partial_book_preserves_original_readiness_checks(monkeypatch, image, status):
    book = preview()
    book["pages"][0]["image_base64"] = image
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    result = asyncio.run(server._coerce_ready_without_images(book))
    assert result["status"] == status
    assert result["pages"] == db.storybooks.docs[0]["pages"]
    assert bool(db.storybooks.updates) == (status == "failed")


@pytest.mark.parametrize("image, review_flags, expected_error", [
    ("", [], "page 20"),
    (SAMPLE, [{"page": 20, "resolved": False, "issues": ["unsafe symbol"]}], "review is still pending"),
])
def test_preview_last_page_failures_remain_failed(monkeypatch, image, review_flags, expected_error):
    db = fake_db(preview(status="generating"))
    monkeypatch.setattr(server, "db", db)

    async def generate(*_args, preview_only):
        assert preview_only is True
        book = preview(is_preview=False, review_flags=review_flags, pages=[
            {"image_base64": SAMPLE} for _ in range(20)
        ])
        book["pages"][-1]["image_base64"] = image
        return {key: value for key, value in book.items() if key not in ("_id", "status")}

    monkeypatch.setattr(server, "generate_storybook", generate)
    asyncio.run(server._run_generation(BOOK_ID, story_input(), str(USER_ID)))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "failed"
    assert expected_error in stored["error"]
    assert any(f["page"] == 20 and not f["resolved"] for f in stored["review_flags"])
    assert all(p["image_base64"] for p in stored["pages"])


def test_paid_payment_races_atomically_schedule_one_completion(monkeypatch):
    db = fake_db(preview())
    db.payment_transactions = Collection({"session_id": "cs_paid", "payment_status": "pending"})
    db.users = Collection({"_id": USER_ID, "email": "jane@example.com"})
    db.orders = Collection({
        "_id": ORDER_ID,
        "session_id": "cs_paid",
        "storybook_id": str(BOOK_ID),
        "user_id": str(USER_ID),
        "amount": 42.5,
        "storybook_title": "Grace's story",
    })
    monkeypatch.setattr(payments, "db", db)
    monkeypatch.setattr(server, "db", db)
    calls = []
    email_calls = []

    async def complete(book_id, _token):
        calls.append(book_id)

    monkeypatch.setattr(server, "_run_paid_generation", complete)
    async def notify(order, database):
        email_calls.append((order["_id"], database))
    monkeypatch.setattr(payments, "notify_paid", notify)

    async def run():
        await asyncio.gather(*[payments._mark_paid("cs_paid", "pi_paid") for _ in range(5)])
        await asyncio.sleep(0)
        await payments._mark_paid("cs_paid", "pi_paid")
        await asyncio.sleep(0)

    asyncio.run(run())
    assert calls == [BOOK_ID]
    assert len(email_calls) == 1
    assert all(call == (ORDER_ID, db) for call in email_calls)
    book = db.storybooks.docs[0]
    assert book["is_paid"] is True and book["completion_started"] is True
    assert book["paid_amount"] == 42.5
    assert book["status"] == "generating"
    assert book["order_id"] == str(ORDER_ID)


def test_repeated_paid_polling_never_restarts_a_completed_book(monkeypatch):
    db = fake_db(preview(is_preview=False, pages=[{"image_base64": SAMPLE}] * 20))
    db.payment_transactions = Collection({"session_id": "cs_paid", "payment_status": "paid"})
    db.orders = Collection({"_id": ORDER_ID, "session_id": "cs_paid", "storybook_id": str(BOOK_ID),
                            "paid_at": "2026-01-01T12:00:00+00:00"})
    monkeypatch.setattr(payments, "db", db)
    monkeypatch.setattr(server, "db", db)

    async def forbidden(_book_id, _token):
        raise AssertionError("A completed book must never restart generation")

    monkeypatch.setattr(server, "_run_paid_generation", forbidden)

    async def run():
        await asyncio.gather(*[payments._mark_paid("cs_paid", "pi_paid") for _ in range(3)])
        await asyncio.sleep(0)

    asyncio.run(run())
    assert db.storybooks.docs[0]["status"] == "ready"
    assert db.storybooks.docs[0]["paid_at"] == "2026-01-01T12:00:00+00:00"
    assert db.storybooks.docs[0]["is_preview"] is False
    assert db.storybooks.docs[0]["is_paid"] is True
    assert not db.storybooks.docs[0].get("completion_started")
    assert all(page["image_base64"] == SAMPLE for page in db.storybooks.docs[0]["pages"])


def test_completed_but_unpaid_stripe_session_does_not_start_generation(monkeypatch):
    db = fake_db()
    db.payment_transactions = Collection({"session_id": "cs_unpaid", "user_id": str(USER_ID),
                                         "status": "initiated", "payment_status": "pending"})
    monkeypatch.setattr(payments, "db", db)
    monkeypatch.setattr(payments.stripe, "api_key", "test-key")
    monkeypatch.setattr(payments.stripe.checkout.Session, "retrieve",
                        lambda _id: SimpleNamespace(status="complete", payment_status="unpaid", payment_intent=None))

    async def forbidden(*_args):
        raise AssertionError("Only verified paid sessions may complete the book")

    monkeypatch.setattr(payments, "_mark_paid", forbidden)
    result = asyncio.run(payments.payment_status("cs_unpaid", current={"_id": USER_ID}))
    assert result["payment_status"] == "pending"


@pytest.mark.parametrize("payment_status", [None, "unpaid"])
def test_signed_completed_webhook_still_requires_verified_paid_state(monkeypatch, payment_status):
    monkeypatch.setattr(payments, "STRIPE_WEBHOOK_SECRET", "test-signing-key")
    event = {"type": "checkout.session.completed", "data": {"object": {"id": "cs_unpaid"}}}
    if payment_status:
        event["data"]["object"]["payment_status"] = payment_status
    monkeypatch.setattr(payments.stripe.Webhook, "construct_event", lambda *_args: event)

    async def forbidden(*_args):
        raise AssertionError("No paid verification in the Stripe event")

    monkeypatch.setattr(payments, "_mark_paid", forbidden)

    class Request:
        headers = {"stripe-signature": "test-signature"}

        async def body(self):
            return b"{}"

    assert asyncio.run(payments.stripe_webhook(Request())) == {"status": "ok"}


def test_paid_completion_failures_keep_review_flags_and_page_numbers(monkeypatch):
    book = preview(is_paid=True, completion_started=True, status="generating",
                   completion_token="lease", completion_lease_until=(datetime.now(timezone.utc) + timedelta(seconds=90)).isoformat())
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)

    async def image(prompt, *_args, **_kwargs):
        return "" if prompt.endswith("2.") else SAMPLE

    async def review(_img, **_kwargs):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    asyncio.run(server._run_paid_generation(BOOK_ID, "lease"))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "failed"
    assert stored["needs_review"] is True
    assert stored["pages"][0]["image_base64"] == SAMPLE
    assert "page 2" in stored["error"]
    assert "support" in stored["error"]
    assert "retry creating" not in stored["error"]
    assert any(f["page"] == 2 and not f["resolved"] for f in stored["review_flags"])


@pytest.mark.parametrize("fails_review", [True, False])
def test_paid_review_and_provider_errors_direct_customer_to_support(monkeypatch, fails_review):
    book = preview(is_paid=True, status="generating", completion_token="lease",
                   completion_lease_until=(datetime.now(timezone.utc) + timedelta(seconds=90)).isoformat())
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)

    async def complete(*_args, **_kwargs):
        if not fails_review:
            raise RuntimeError("Provider unavailable")
        return {"is_preview": False, "pages": [{**p, "image_base64": SAMPLE} for p in book["pages"]],
                "review_flags": [{"page": 2, "resolved": False, "issues": ["unsafe symbol"]}],
                "needs_review": True}

    monkeypatch.setattr(server, "complete_storybook", complete)
    asyncio.run(server._run_generation(BOOK_ID, story_input(), str(USER_ID), paid_book=book, completion_token="lease"))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "failed"
    assert "support" in stored["error"]
    assert "no new purchase" in stored["error"]
    assert "retry creating" not in stored["error"]


def test_preview_edits_are_literal_and_sync_input_without_regeneration(monkeypatch):
    text = "Grace.* is joyful, not GraceXYZ. " + " ".join(["word"] * 35)
    book = preview(recipient_name="Grace.*", title="Grace.* is loved",
                   pages=[{"text": text, "illustration_prompt": "Grace.*", "image_base64": SAMPLE}] * 20)
    book["generation_input"]["recipient_name"] = "Grace.*"
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(
        {"recipient_name": "Hope", "occasion": "Graduation", "dedication": "For you",
         "closing_blessing": "Peace be with you", "back_cover_message": "Well done!"}),
        current={"_id": USER_ID}))
    assert result["recipient_name"] == "Hope"
    assert result["title"] == "Hope is loved"
    assert result["pages"][0]["text"] == "Hope is joyful, not GraceXYZ. " + " ".join(["word"] * 35)
    assert result["pages"][0]["image_base64"] == SAMPLE
    assert result["dedication"] == "For you"
    assert result["closing_blessing"] == "Peace be with you"
    assert result["back_cover_message"] == "Well done!"
    assert result["generation_input"]["recipient_name"] == "Hope"
    assert result["generation_input"]["occasion"] == "Graduation"
    assert result["generation_input"]["back_cover_message"] == "Well done!"
    query = db.storybooks.updates[0][0]
    assert query["user_id"] == str(USER_ID)
    assert query["status"] == "ready"
    assert query["print_order_placed"] == {"$ne": True}


@pytest.mark.parametrize("concurrent_change", [
    {"print_order_placed": True},
    {"user_id": str(ORDER_ID)},
    {"status": "generating"},
])
def test_preview_edit_atomic_claim_rejects_changes_after_ownership_lookup(monkeypatch, concurrent_change):
    db = fake_db(preview())
    original_update = db.storybooks.update_one

    async def racing_update(query, update):
        db.storybooks.docs[0].update(concurrent_change)
        return await original_update(query, update)

    monkeypatch.setattr(db.storybooks, "update_one", racing_update)
    monkeypatch.setattr(server, "db", db)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest({"recipient_name": "Hope"}), current={"_id": USER_ID}))
    assert exc.value.status_code == 409
    assert db.storybooks.docs[0]["recipient_name"] == "Grace"


@pytest.mark.parametrize("status, is_paid", [("ready", False), ("ready", True), ("paid", True)])
def test_unchanged_ready_or_legacy_paid_edits_succeed_before_print_claim(monkeypatch, status, is_paid):
    db = fake_db(preview(status=status, is_paid=is_paid, is_preview=not is_paid))
    monkeypatch.setattr(server, "db", db)
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest({"recipient_name": "Grace"}), current={"_id": USER_ID}))
    assert result["recipient_name"] == "Grace"
    assert result["metadata_revision"] == 1
    assert result["status"] == status
    assert db.storybooks.updates[0][0]["status"] == status


def test_longer_name_edit_preserves_story_if_literal_replacement_would_overflow(monkeypatch):
    text = "Grace " + " ".join(["word"] * 49)
    book = preview(pages=[{"text": text, "illustration_prompt": text, "image_base64": SAMPLE}] * 20)
    monkeypatch.setattr(server, "db", fake_db(book))
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(
        {"recipient_name": "Grace Marie"}), current={"_id": USER_ID}))
    assert result["recipient_name"] == "Grace Marie"
    assert result["title"] == "Grace Marie's day"
    assert result["dedication"] == "For Grace Marie"
    assert result["generation_input"]["recipient_name"] == "Grace Marie"
    assert result["pages"] == book["pages"]
    assert all(story_service._count_words(page["text"]) == 50 for page in result["pages"])


def test_shorter_name_preserves_story_if_literal_replacement_would_drop_below_40(monkeypatch):
    text = "Grace Marie " + " ".join(["word"] * 38)
    book = preview(recipient_name="Grace Marie", title="Grace Marie's day",
                   pages=[{"text": text, "illustration_prompt": text, "image_base64": SAMPLE}] * 20)
    monkeypatch.setattr(server, "db", fake_db(book))
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(
        {"recipient_name": "Grace"}), current={"_id": USER_ID}))
    assert result["recipient_name"] == "Grace"
    assert result["title"] == "Grace's day"
    assert result["pages"] == book["pages"]
    assert all(story_service._count_words(page["text"]) == 40 for page in result["pages"])


@pytest.mark.parametrize("edits, expected_message", [
    ({"occasion": "Graduation"}, "Graduation"),
    ({"occasion": "Graduation", "recipient_name": "Hope"}, "Graduation"),
    ({"occasion": "Graduation", "back_cover_message": "Well done!"}, "Well done!"),
    ({"occasion": "Birthday"}, "Love, Grace"),
])
def test_occasion_edit_updates_back_cover_message_unless_explicit_or_unchanged(monkeypatch, edits, expected_message):
    book = preview(cover_image="data:image/jpeg;base64,front", back_cover_image="data:image/jpeg;base64,back")
    monkeypatch.setattr(server, "db", fake_db(book))
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(edits), current={"_id": USER_ID}))
    assert result["back_cover_message"] == expected_message
    if edits["occasion"] != book["occasion"]:
        assert result["generation_input"]["back_cover_message"] == expected_message
    assert result["cover_image"] == book["cover_image"]
    assert result["back_cover_image"] == book["back_cover_image"]


def test_name_only_four_field_save_preserves_custom_wishes(monkeypatch):
    book = preview(back_cover_message="Happy birthday, Grace! Love from all of us.")
    book["generation_input"]["back_cover_message"] = book["back_cover_message"]
    monkeypatch.setattr(server, "db", fake_db(book))
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest({
        "recipient_name": "Hope", "occasion": book["occasion"],
        "dedication": "For you", "closing_blessing": "Peace be with you",
    }), current={"_id": USER_ID}))
    assert result["back_cover_message"] == book["back_cover_message"]
    assert result["generation_input"]["back_cover_message"] == book["back_cover_message"]


@pytest.mark.parametrize("body", [
    {"recipient_name": "x" * 61}, {"recipient_name": " "}, {"occasion": "x" * 101}, {"occasion": ""},
    {"dedication": "x" * 301}, {"closing_blessing": "x" * 301}, {"back_cover_message": "x" * 301},
    {"is_paid": True}, {"recipient_name": None}, [],
])
def test_invalid_preview_edits_return_standard_422(monkeypatch, body):
    monkeypatch.setattr(server, "db", fake_db(preview()))
    monkeypatch.setattr(server.app.state, "database_available", True)

    async def current():
        return {"_id": USER_ID}

    monkeypatch.setitem(server.app.dependency_overrides, server.get_current_user, current)

    async def request():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://testserver") as client:
            return await client.put(f"/api/storybooks/{BOOK_ID}/preview-edit", json=body)

    response = asyncio.run(request())
    assert response.status_code == 422
    assert response.json()["detail"]


def test_preview_edit_openapi_exposes_typed_body_and_limits():
    operation = server.app.openapi()["paths"]["/api/storybooks/{book_id}/preview-edit"]["put"]
    body = operation["requestBody"]["content"]["application/json"]["schema"]
    assert body["$ref"].endswith("/PreviewEditInput")
    schema = server.app.openapi()["components"]["schemas"]["PreviewEditInput"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["recipient_name"]["maxLength"] == 60
    assert schema["properties"]["occasion"]["maxLength"] == 100
    for field in ("dedication", "closing_blessing", "back_cover_message"):
        assert schema["properties"][field]["maxLength"] == 300


@pytest.mark.parametrize("book_id, owner, status", [
    ("bad-id", USER_ID, 400), (str(BOOK_ID), ORDER_ID, 404),
])
def test_preview_edit_ownership_and_id_validation(monkeypatch, book_id, owner, status):
    monkeypatch.setattr(server, "db", fake_db(preview()))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.edit_preview(book_id, EditRequest({}), current={"_id": owner}))
    assert exc.value.status_code == status


@pytest.mark.parametrize("overrides", [
    {"status": "generating"}, {"status": "failed"}, {"print_order_placed": True},
    {"print_order_id": "print-123"},
    {"status": "paid", "is_paid": True, "print_order_placed": True},
])
def test_edits_block_after_claim_or_outside_ready_state(monkeypatch, overrides):
    monkeypatch.setattr(server, "db", fake_db(preview(**overrides)))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest({}), current={"_id": USER_ID}))
    assert exc.value.status_code == 409


def test_concurrent_creation_claims_only_one_daily_preview(monkeypatch):
    db = fake_db()
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(server, "MAX_STORYBOOKS_PER_DAY", 1)
    calls = []

    async def generate(*args):
        calls.append(args)

    monkeypatch.setattr(server, "_run_generation", generate)

    async def run():
        results = await asyncio.gather(*[
            server.create_storybook(story_input(), current={"_id": USER_ID}) for _ in range(5)
        ], return_exceptions=True)
        await asyncio.sleep(0)
        return results

    results = asyncio.run(run())
    assert len([r for r in results if isinstance(r, dict)]) == 1
    assert all(r.status_code == 429 for r in results if isinstance(r, HTTPException))
    assert len(db.storybooks.docs) == len(calls) == 1
    assert db.storybooks.docs[0]["is_preview"] is False
    assert db.storybooks.docs[0]["generation_input"]["page_count"] == 20
    assert len(db.users.docs[0]["preview_quota_claims"]) == 1


def test_quota_rolls_over_and_respects_configured_limit(monkeypatch):
    db = fake_db()
    db.users.docs[0]["preview_quota_claims"] = [
        (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
    ]
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(server, "MAX_STORYBOOKS_PER_DAY", 2)

    async def run():
        await server._claim_preview_quota(USER_ID)
        await server._claim_preview_quota(USER_ID)
        with pytest.raises(HTTPException) as exc:
            await server._claim_preview_quota(USER_ID)
        assert exc.value.status_code == 429

    asyncio.run(run())
    assert len(db.users.docs[0]["preview_quota_claims"]) == 2
    assert all(claim > (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
               for claim in db.users.docs[0]["preview_quota_claims"])


def test_rolling_quota_does_not_reset_at_utc_midnight(monkeypatch):
    db = fake_db()
    db.users.docs[0]["preview_quota_claims"] = ["2026-01-01T23:59:00+00:00"]

    class Clock:
        @classmethod
        def now(cls, tz):
            return datetime(2026, 1, 2, 0, 1, tzinfo=tz)

    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(server, "datetime", Clock)
    monkeypatch.setattr(server, "MAX_STORYBOOKS_PER_DAY", 1)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server._claim_preview_quota(USER_ID))
    assert exc.value.status_code == 429
    assert db.users.docs[0]["preview_quota_claims"] == ["2026-01-01T23:59:00+00:00"]


def test_invalid_photo_does_not_consume_daily_quota(monkeypatch):
    db = fake_db()
    monkeypatch.setattr(server, "db", db)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.create_storybook(story_input(photo_ids=[str(ORDER_ID)], photo_consent=True), current={"_id": USER_ID}))
    assert exc.value.status_code == 404
    assert "preview_quota_claims" not in db.users.docs[0]
    assert not db.storybooks.docs


def print_input(**kwargs):
    return CreatePrintOrderInput(storybook_id=str(BOOK_ID), shipping_address=ShippingAddress(
        name="Grace", street1="1 Main Street", city="Charlotte", state_code="NC", country_code="US", postcode="28202",
    ), **kwargs)


def test_print_requires_explicit_true_approval_before_provider_access():
    body = print_input()
    assert body.approved_for_print is False
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(body, current={"_id": USER_ID}))
    assert exc.value.status_code == 422
    for approval in ("true", 1):
        with pytest.raises(ValidationError):
            print_input(approved_for_print=approval)


@pytest.mark.parametrize("overrides", [
    {"is_preview": True},
    {"is_preview": False, "needs_review": True},
    {"is_preview": False, "review_flags": [{"page": 2, "resolved": False}]},
    {"is_preview": False},
])
def test_print_rejects_paid_preview_unreviewed_or_missing_images(monkeypatch, overrides):
    monkeypatch.setattr(print_orders, "db", fake_db(preview(is_paid=True, **overrides)))
    monkeypatch.setattr(print_orders, "_require_rpi_configured", lambda: SimpleNamespace(sku="TEST"))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(print_orders.create_print_order(print_input(approved_for_print=True), current={"_id": USER_ID, "email": "grace@example.com"}))
    assert exc.value.status_code == 409


def test_fixed_input_models_and_storybook_default():
    assert Storybook(user_id="u", recipient_name="Grace", occasion="Birthday", tradition="Christian").page_count == 20
    for count in (5, 19, 21):
        with pytest.raises(ValidationError):
            story_input(page_count=count)
        with pytest.raises(ValidationError):
            print_input(page_count=count)
    for quantity in (0, 2, 20):
        with pytest.raises(ValidationError):
            print_input(quantity=quantity)


def test_generation_input_is_not_exposed_in_public_gift():
    public = server._public_book(preview(completion_started=True, approved_for_print=True,
                                         approved_at="2026-01-01", approved_by=str(USER_ID),
                                         print_order_placed=True, print_order_id="print-123"), {"name": "Sender"})
    for field in ("generation_input", "metadata_revision", "photo_metadata", "paid_at",
                  "share_token", "share_enabled", "order_id", "review_flags", "user_id",
                  "completion_started", "approved_for_print", "approved_at", "approved_by",
                  "print_order_placed", "print_order_id"):
        assert field not in public


def test_download_preserves_uploaded_photos_for_reader_and_print_covers(monkeypatch):
    db = fake_db(preview(is_preview=False, is_paid=True, pages=[{"image_base64": SAMPLE}] * 20))
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(server, "build_pdf", lambda _book: b"%PDF book")

    async def forbidden(_book):
        raise AssertionError("Downloading must not delete the permanent cover photos")

    monkeypatch.setattr(server, "_delete_book_photos", forbidden)
    response = asyncio.run(server.download_storybook(str(BOOK_ID), current={"_id": USER_ID}))
    assert response.body == b"%PDF book"
    assert response.media_type == "application/pdf"
    assert not db.photos.updates


def test_explicit_book_deletion_still_cleans_up_uploaded_photos(monkeypatch):
    db = fake_db(preview())
    monkeypatch.setattr(server, "db", db)
    cleaned = []

    async def cleanup(book):
        cleaned.append(book["_id"])

    monkeypatch.setattr(server, "_delete_book_photos", cleanup)
    assert asyncio.run(server.delete_storybook(str(BOOK_ID), current={"_id": USER_ID})) == {"ok": True}
    assert cleaned == [BOOK_ID]
    assert not db.storybooks.docs


@pytest.mark.parametrize("endpoint", ["download", "share"])
@pytest.mark.parametrize("overrides", [
    {"is_preview": True},
    {"is_preview": False, "status": "generating"},
    {"is_preview": False, "status": "failed"},
])
def test_download_and_share_block_paid_preview_or_incomplete_books(monkeypatch, endpoint, overrides):
    monkeypatch.setattr(server, "db", fake_db(preview(is_paid=True, **overrides)))
    with pytest.raises(HTTPException) as exc:
        if endpoint == "download":
            asyncio.run(server.download_storybook(str(BOOK_ID), current={"_id": USER_ID}))
        else:
            asyncio.run(server.share_storybook(str(BOOK_ID), ShareInput(), current={"_id": USER_ID}))
    assert exc.value.status_code == 409


@pytest.mark.parametrize("overrides", [
    {"is_preview": True},
    {"is_preview": False, "status": "generating"},
    {"is_preview": False, "status": "failed"},
])
def test_shared_read_rejects_paid_previews_and_incomplete_books(monkeypatch, overrides):
    monkeypatch.setattr(server, "db", fake_db(preview(
        is_paid=True, share_enabled=True, share_token="gift-token", **overrides)))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.get_shared("gift-token"))
    assert exc.value.status_code == 404


def test_completed_paid_book_can_be_shared_and_public_metadata_is_filtered(monkeypatch):
    db = fake_db(preview(is_paid=True, is_preview=False, pages=[
        {"page_number": i + 1, "image_base64": SAMPLE, "text": "Grace"} for i in range(20)
    ]))
    monkeypatch.setattr(server, "db", db)
    shared = asyncio.run(server.share_storybook(str(BOOK_ID), ShareInput(message="A gift"), current={"_id": USER_ID}))
    public = asyncio.run(server.get_shared(shared["share_token"]))
    assert public["share_message"] == "A gift"
    assert public["is_preview"] is False
    assert "generation_input" not in public
    assert "metadata_revision" not in public


def test_share_atomic_query_blocks_state_change_after_lookup(monkeypatch):
    db = fake_db(preview(is_paid=True, is_preview=False))
    original_update = db.storybooks.update_one

    async def update(query, values):
        db.storybooks.docs[0]["is_preview"] = True
        return await original_update(query, values)

    monkeypatch.setattr(db.storybooks, "update_one", update)
    monkeypatch.setattr(server, "db", db)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.share_storybook(str(BOOK_ID), ShareInput(), current={"_id": USER_ID}))
    assert exc.value.status_code == 409
    assert not db.storybooks.docs[0].get("share_enabled")


def test_preview_uses_selected_uploaded_photos_as_both_cover_data_urls(monkeypatch):
    db = fake_db(preview(status="generating"))
    monkeypatch.setattr(server, "db", db)
    body = story_input(
        photo_ids=["front-photo", "back-photo"], photo_consent=True,
        front_cover_photo_id="back-photo", back_cover_photo_id="front-photo",
    )

    async def refs(photo_ids, _user_id):
        assert photo_ids == body.photo_ids
        return ["first-upload", "second-upload"]

    async def generate(_body, _refs, *, preview_only):
        assert preview_only is True
        book = preview(is_preview=False)
        for page in book["pages"]:
            page["image_base64"] = SAMPLE
        return {key: value for key, value in book.items() if key not in ("_id", "status")}

    monkeypatch.setattr(server, "_load_refs", refs)
    monkeypatch.setattr(server, "generate_storybook", generate)
    asyncio.run(server._run_generation(BOOK_ID, body, str(USER_ID)))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "ready"
    assert stored["cover_image"] == "data:image/jpeg;base64,second-upload"
    assert stored["back_cover_image"] == "data:image/jpeg;base64,first-upload"
    model = Storybook.from_mongo(stored).model_dump()
    assert model["back_cover_image"] == stored["back_cover_image"]
    fetched = asyncio.run(server.get_storybook(str(BOOK_ID), current={"_id": USER_ID}))
    assert fetched["cover_image"] == stored["cover_image"]
    assert fetched["back_cover_image"] == stored["back_cover_image"]


def test_cover_ref_selection_does_not_shift_when_an_upload_is_missing(monkeypatch):
    body = story_input(photo_ids=["missing-photo", "front-photo", "back-photo"],
                       front_cover_photo_id="front-photo", back_cover_photo_id="back-photo")
    calls = []

    async def refs(photo_ids, _user_id):
        calls.append(photo_ids)
        return [f"ref-{photo_ids[0]}"]

    monkeypatch.setattr(server, "_load_refs", refs)
    result = asyncio.run(server._load_cover_images(body, str(USER_ID), ["ref-front-photo", "ref-back-photo"]))
    assert calls == [["front-photo"], ["back-photo"]]
    assert result["cover_image"] == "data:image/jpeg;base64,ref-front-photo"
    assert result["back_cover_image"] == "data:image/jpeg;base64,ref-back-photo"


@pytest.mark.parametrize("lease", ["expired", "missing"])
def test_owned_polls_recover_interrupted_claim_once_without_another_payment(monkeypatch, lease):
    book = preview(is_paid=True, status="generating", completion_started=True, completion_token="dead-worker")
    if lease == "expired":
        book["completion_lease_until"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    started = []

    async def worker(book_id, token):
        started.append((book_id, token))

    monkeypatch.setattr(server, "_run_paid_generation", worker)

    async def run():
        responses = await asyncio.gather(*[
            server.get_storybook(str(BOOK_ID), current={"_id": USER_ID}) for _ in range(6)
        ])
        await asyncio.sleep(0)
        return responses

    responses = asyncio.run(run())
    assert len(started) == 1 and started[0][0] == BOOK_ID
    assert started[0][1] != "dead-worker"
    assert all(response["status"] == "generating" for response in responses)
    stored = db.storybooks.docs[0]
    remaining = datetime.fromisoformat(stored["completion_lease_until"]) - datetime.now(timezone.utc)
    assert 60 < remaining.total_seconds() <= 120
    assert stored["completion_token"] == started[0][1]
    assert not db.payment_transactions.docs


def test_completion_reuses_all_reviewed_checkpoints_and_only_generates_missing_pages(monkeypatch):
    book = preview(is_paid=True)
    for index in range(1, 6):
        book["pages"][index].update(image_base64=f"checkpoint-{index}", image_reviewed=True)
    book["review_flags"] = [{"page": 3, "resolved": True, "regenerated": True, "issues": ["corrected"]}]
    generated = []
    checkpointed = []

    async def image(prompt, *_args, **_kwargs):
        generated.append(prompt)
        return SAMPLE

    async def review(_image, **_kwargs):
        return {"ok": True, "issues": []}

    async def checkpoint(number, page, flags):
        assert page["image_reviewed"] is True
        checkpointed.append(number)

    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    result = asyncio.run(story_service.complete_storybook(book, story_input(), on_page_ready=checkpoint))
    assert len(generated) == 14
    assert generated == [page["illustration_prompt"] for page in book["pages"][6:]]
    assert sorted(checkpointed) == list(range(7, 21))
    assert result["pages"][:6] == book["pages"][:6]
    assert [p["text"] for p in result["pages"]] == [p["text"] for p in book["pages"]]
    assert result["review_flags"] == book["review_flags"]


def test_crash_after_one_reviewed_page_recovers_without_regenerating_that_page(monkeypatch):
    book = preview(is_paid=True, status="generating", completion_started=True, completion_token="old",
                   completion_lease_until=(datetime.now(timezone.utc) + timedelta(seconds=90)).isoformat())
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    original_update = db.storybooks.update_one
    regenerated = []

    async def run():
        checkpointed = asyncio.Event()
        blocked = asyncio.Event()

        async def update(query, values):
            result = await original_update(query, values)
            if "pages.1.image_base64" in values.get("$set", {}) and result.matched_count:
                checkpointed.set()
            return result

        async def first_image(prompt, *_args, **_kwargs):
            if prompt == book["pages"][1]["illustration_prompt"]:
                return "reviewed-checkpoint"
            await blocked.wait()
            return SAMPLE

        async def review(_image, **_kwargs):
            return {"ok": True, "issues": []}

        monkeypatch.setattr(db.storybooks, "update_one", update)
        monkeypatch.setattr(story_service, "_generate_image", first_image)
        monkeypatch.setattr(story_service, "review_image", review)
        interrupted = asyncio.create_task(server._run_paid_generation(BOOK_ID, "old"))
        await asyncio.wait_for(checkpointed.wait(), 2)
        assert db.storybooks.docs[0]["pages"][1]["image_reviewed"] is True
        assert db.storybooks.docs[0]["status"] == "generating"
        interrupted.cancel()
        await asyncio.gather(interrupted, return_exceptions=True)
        db.storybooks.docs[0]["completion_lease_until"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()

        async def remaining_image(prompt, *_args, **_kwargs):
            regenerated.append(prompt)
            return SAMPLE

        monkeypatch.setattr(story_service, "_generate_image", remaining_image)
        before = set(server._bg_tasks)
        await server.recover_paid_completions()
        await asyncio.gather(*[task for task in server._bg_tasks if task not in before])

    asyncio.run(run())
    stored = db.storybooks.docs[0]
    assert stored["status"] == "ready" and stored["is_preview"] is False
    assert stored["pages"][0] == book["pages"][0]
    assert stored["pages"][1]["image_base64"] == "reviewed-checkpoint"
    assert len(regenerated) == 18
    assert book["pages"][1]["illustration_prompt"] not in regenerated
    assert [p["text"] for p in stored["pages"]] == [p["text"] for p in book["pages"]]
    assert "completion_token" not in stored and "completion_lease_until" not in stored


@pytest.mark.parametrize("reason", ["new-owner", "expired"])
def test_stale_or_expired_worker_cannot_checkpoint_or_finalize(monkeypatch, reason):
    book = preview(is_paid=True, status="generating", completion_token="new" if reason == "new-owner" else "old",
                   completion_lease_until=(datetime.now(timezone.utc) + timedelta(
                       seconds=90 if reason == "new-owner" else -1)).isoformat())
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    before = deepcopy(db.storybooks.docs[0])
    with pytest.raises(server._CompletionStopped):
        asyncio.run(server._checkpoint_paid_page(BOOK_ID, "old", 2, {"image_base64": SAMPLE}, []))
    with pytest.raises(server._CompletionStopped):
        asyncio.run(server._save_generation(BOOK_ID, {"status": "ready", "pages": []}, "old"))
    assert db.storybooks.docs[0] == before


def test_heartbeat_keeps_slow_alive_worker_from_being_reclaimed(monkeypatch):
    now = {"value": datetime.now(timezone.utc), "ticks": 0}

    class Clock:
        @classmethod
        def now(cls, _tz):
            return now["value"]

    book = preview(is_paid=True, status="generating", completion_started=True, completion_token="alive",
                   completion_lease_until=(now["value"] + timedelta(seconds=90)).isoformat())
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(server, "datetime", Clock)
    monkeypatch.setattr(server, "utcnow_iso", lambda: now["value"].isoformat())
    monkeypatch.setattr(server, "COMPLETION_HEARTBEAT_SECONDS", 0.001)
    original_update = db.storybooks.update_one
    completed_calls = []

    async def run():
        heartbeat_seen = asyncio.Event()
        blocked = asyncio.Event()

        async def update(query, values):
            result = await original_update(query, values)
            if "completion_lease_until" in values.get("$set", {}) and result.matched_count:
                now["ticks"] += 1
                now["value"] += timedelta(seconds=30)
                if now["ticks"] >= 4:
                    heartbeat_seen.set()
            return result

        async def slow_complete(*_args, **_kwargs):
            completed_calls.append(True)
            await blocked.wait()

        monkeypatch.setattr(db.storybooks, "update_one", update)
        monkeypatch.setattr(server, "complete_storybook", slow_complete)
        worker = asyncio.create_task(server._run_paid_generation(BOOK_ID, "alive"))
        try:
            await asyncio.wait_for(heartbeat_seen.wait(), 2)
            await asyncio.gather(*[
                server.get_storybook(str(BOOK_ID), current={"_id": USER_ID}) for _ in range(4)
            ])
            assert db.storybooks.docs[0]["completion_token"] == "alive"
            assert completed_calls == [True]
            assert datetime.fromisoformat(db.storybooks.docs[0]["completion_lease_until"]) > now["value"]
        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)

    asyncio.run(run())


def test_recovery_does_not_retry_unsafe_failed_books(monkeypatch):
    book = preview(is_paid=True, status="failed", needs_review=True,
                   review_flags=[{"page": 2, "resolved": False, "issues": ["unsafe"]}],
                   completion_started=True, completion_lease_until="2000-01-01T00:00:00+00:00")
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)

    async def forbidden(*_args):
        raise AssertionError("Unsafe failed books require support, not automatic retry")

    monkeypatch.setattr(server, "_run_paid_generation", forbidden)

    async def run():
        await server.recover_paid_completions()
        result = await server.get_storybook(str(BOOK_ID), current={"_id": USER_ID})
        await asyncio.sleep(0)
        return result

    assert asyncio.run(run())["status"] == "failed"
    assert db.storybooks.docs[0]["review_flags"] == book["review_flags"]


def test_startup_recovery_loop_starts_once_and_scans_without_payment(monkeypatch):
    monkeypatch.setattr(server, "_completion_recovery_task", None)
    monkeypatch.setattr(server, "COMPLETION_HEARTBEAT_SECONDS", 0.001)

    async def run():
        scanned = asyncio.Event()

        async def recover():
            scanned.set()
            raise asyncio.CancelledError

        monkeypatch.setattr(server, "recover_paid_completions", recover)
        server._start_completion_recovery()
        task = server._completion_recovery_task
        server._start_completion_recovery()
        assert task is server._completion_recovery_task
        await asyncio.wait_for(scanned.wait(), 2)
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())


FALLBACK = server.FALLBACK_IMAGE_DATA_URL


def failed_preview(**kwargs):
    book = preview(is_preview=False, status="failed", needs_review=True,
                   error="Illustration generation failed for page 4 and page 9. Please retry illustration generation; your story and details are kept, and no new preview is used.",
                   review_flags=[
                       {"page": 4, "issues": ["generation failed"], "regenerated": False, "resolved": False},
                       {"page": 9, "issues": ["generation failed"], "regenerated": False, "resolved": False},
                       {"page": 12, "issues": ["unsafe symbol"], "regenerated": False, "resolved": False},
                       {"page": 2, "issues": ["old"], "regenerated": True, "resolved": True},
                   ])
    for page in book["pages"]:
        page["image_base64"] = SAMPLE
        page["image_reviewed"] = True
    for number in (4, 9):
        book["pages"][number - 1]["image_base64"] = FALLBACK
        book["pages"][number - 1]["image_reviewed"] = False
    book["pages"][11]["image_reviewed"] = False
    book.update(kwargs)
    return book


def run_retry(db, book_id=str(BOOK_ID), user_id=USER_ID):
    async def run():
        result = await server.retry_storybook_generation(book_id, current={"_id": user_id})
        await asyncio.gather(*list(server._bg_tasks))
        return result
    return asyncio.run(run())


def test_retry_regenerates_only_failed_pages_without_quota_or_text_changes(monkeypatch, caplog):
    db = fake_db(failed_preview())
    monkeypatch.setattr(server, "db", db)
    prompts = []

    async def text(_body):
        raise AssertionError("retry must not rewrite the story")

    async def image(prompt, *_args, **_kwargs):
        prompts.append(prompt)
        return "data:image/jpeg;base64,retried"

    async def review(_image, **_kwargs):
        return {"ok": True, "issues": []}

    async def quota(_user_id):
        raise AssertionError("retry must not claim preview quota")

    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    monkeypatch.setattr(server, "_claim_preview_quota", quota)
    original_pages = deepcopy(db.storybooks.docs[0]["pages"])
    with caplog.at_level("INFO", logger=server.logger.name):
        result = run_retry(db)
    assert result["status"] == "generating" and result["error"] == ""
    assert f"retry generation initiated for book {BOOK_ID}" in caplog.text
    assert prompts == ["Grace scene 4.", "Grace scene 9.", "Grace scene 12."]
    stored = db.storybooks.docs[0]
    assert stored["status"] == "ready" and stored["error"] == "" and stored["needs_review"] is False
    assert stored["title"] == "Grace's day"
    for idx, page in enumerate(stored["pages"]):
        assert page["text"] == original_pages[idx]["text"]
        expected = "data:image/jpeg;base64,retried" if idx + 1 in (4, 9, 12) else SAMPLE
        assert page["image_base64"] == expected and page["image_reviewed"]
    assert stored["review_flags"] == [{"page": 2, "issues": ["old"], "regenerated": True, "resolved": True}]
    assert "preview_quota_claims" not in db.users.docs[0]
    assert len(db.storybooks.docs) == 1


def test_retry_that_fails_again_stays_retryable(monkeypatch):
    db = fake_db(failed_preview())
    monkeypatch.setattr(server, "db", db)
    calls = []

    async def image(prompt, *_args, **_kwargs):
        calls.append(prompt)
        return "" if prompt == "Grace scene 9." else SAMPLE

    async def review(_image, **_kwargs):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    run_retry(db)
    stored = db.storybooks.docs[0]
    assert stored["status"] == "failed" and stored["needs_review"] is True
    assert "page 9" in stored["error"] and "page 4" not in stored["error"]
    assert stored["pages"][3]["image_base64"] == SAMPLE
    assert stored["pages"][8]["image_base64"] == FALLBACK
    assert [f["page"] for f in stored["review_flags"] if not f["resolved"]] == [9]

    calls.clear()
    monkeypatch.setattr(story_service, "_generate_image", lambda prompt, *_a, **_k: asyncio.sleep(0, SAMPLE))
    run_retry(db)
    assert db.storybooks.docs[0]["status"] == "ready"


@pytest.mark.parametrize("overrides, status_code", [
    ({"status": "ready"}, 409),
    ({"status": "generating"}, 409),
    ({"status": "refused"}, 409),
    ({"needs_review": False}, 409),
    ({"is_paid": True}, 409),
    ({"generation_input": None}, 409),
    ({"user_id": "someone-else"}, 404),
])
def test_retry_rejects_ineligible_or_unowned_books(monkeypatch, overrides, status_code):
    db = fake_db(failed_preview(**overrides))
    monkeypatch.setattr(server, "db", db)

    async def generate(*_args, **_kwargs):
        raise AssertionError("generation must not start")

    monkeypatch.setattr(server, "_run_generation", generate)
    with pytest.raises(HTTPException) as exc:
        run_retry(db)
    assert exc.value.status_code == status_code
    assert db.storybooks.docs[0]["status"] == overrides.get("status", "failed")


def test_concurrent_retries_start_only_one_generation(monkeypatch):
    db = fake_db(failed_preview())
    monkeypatch.setattr(server, "db", db)
    calls = []

    async def generate(*args, **kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(server, "_run_generation", generate)

    async def run():
        results = await asyncio.gather(*[
            server.retry_storybook_generation(str(BOOK_ID), current={"_id": USER_ID}) for _ in range(3)
        ], return_exceptions=True)
        await asyncio.sleep(0)
        return results

    results = asyncio.run(run())
    assert len([r for r in results if isinstance(r, dict)]) == len(calls) == 1
    assert all(r.status_code == 409 for r in results if isinstance(r, HTTPException))
    assert calls[0]["retry_book"]["_id"] == BOOK_ID
