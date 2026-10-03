import asyncio
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from bson import ObjectId
from fastapi import HTTPException
from pydantic import ValidationError

import payments
import print_orders
import server
import story_service
from models import CreatePrintOrderInput, CreateStoryInput, ShippingAddress, Storybook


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
        actual = doc.get(key)
        if isinstance(expected, dict):
            for op, value in expected.items():
                if op == "$ne" and actual == value:
                    return False
                if op == "$in" and actual not in value:
                    return False
                if op == "$lt" and (actual is None or actual >= value):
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
                doc.update(update.get("$set", {}))
                for key, increment in update.get("$inc", {}).items():
                    doc[key] = doc.get(key, 0) + increment
                for key in update.get("$unset", {}):
                    doc.pop(key, None)
                return SimpleNamespace(matched_count=1, modified_count=int(doc != old))
        return SimpleNamespace(matched_count=0, modified_count=0)

    async def find_one_and_update(self, query, pipeline):
        for doc in self.docs:
            if matches(doc, query):
                old = deepcopy(doc)
                today = pipeline[0]["$set"]["preview_quota_day"]
                count = doc.get("preview_quota_count", 0) if doc.get("preview_quota_day") == today else 0
                doc.update(preview_quota_day=today, preview_quota_count=count + 1)
                return old
        return None

    async def count_documents(self, query):
        return sum(matches(doc, query) for doc in self.docs)

    async def insert_one(self, doc):
        doc = deepcopy(doc)
        doc.setdefault("_id", ObjectId())
        self.docs.append(doc)
        return SimpleNamespace(inserted_id=doc["_id"])


def fake_db(book=None):
    return SimpleNamespace(
        storybooks=Collection(book) if book else Collection(), users=Collection({"_id": USER_ID}),
        photos=Collection(), orders=Collection(), payment_transactions=Collection(),
    )


class EditRequest:
    def __init__(self, body):
        self.body = body

    async def json(self):
        return self.body


def test_free_preview_generates_text_once_and_only_sample_with_safety_retry(monkeypatch):
    calls = {"text": 0, "images": [], "reviews": []}

    async def text(_body):
        calls["text"] += 1
        return {"allowed": True, "title": "Grace's day", "pages": [{"text": "Grace smiled."}]}

    async def image(prompt, *_args):
        calls["images"].append(prompt)
        return f"image-{len(calls['images'])}"

    async def review(img):
        calls["reviews"].append(img)
        return {"ok": img != "image-1", "issues": ["unsafe symbol"] if img == "image-1" else []}

    monkeypatch.setattr(story_service, "_generate_story_json", text)
    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    book = asyncio.run(story_service.generate_storybook(story_input()))
    assert calls["text"] == 1
    assert len(calls["images"]) == 2
    assert calls["reviews"] == ["image-1", "image-2"]
    assert story_service.RETRY_EMPHASIS in calls["images"][1]
    assert book["is_preview"] is True and book["cover_image"] == ""
    assert len(book["pages"]) == 20
    assert book["pages"][0]["image_base64"] == "image-2"
    assert all(not p["image_base64"] for p in book["pages"][1:])
    assert all(40 <= story_service._count_words(p["text"]) <= 50 for p in book["pages"])
    assert book["review_flags"] == [
        {"page": 1, "issues": ["unsafe symbol"], "regenerated": True, "resolved": True}
    ]


def test_paid_completion_reuses_story_and_sample_and_reviews_remaining_19(monkeypatch):
    book = preview(is_paid=True)
    calls = []

    async def no_text(_body):
        raise AssertionError("Paid completion must never rewrite story text")

    async def image(prompt, *_args):
        calls.append(prompt)
        return f"image-{len(calls)}"

    async def review(_img):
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


def test_missing_images_ignore_preview_blanks_and_uploaded_photo_covers(monkeypatch):
    book = preview()
    assert server._missing_image_slots(book) == []
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    assert asyncio.run(server._coerce_ready_without_images(book))["status"] == "ready"
    assert not db.storybooks.updates
    assert server._missing_image_slots(preview(is_preview=False)) == list(range(2, 21))
    complete = preview(is_preview=False, pages=[{"image_base64": SAMPLE}] * 20)
    assert server._missing_image_slots(complete) == []
    assert server._missing_image_slots({"photo_ids": ["uploaded"], "pages": [{"image_base64": SAMPLE}]}) == []


@pytest.mark.parametrize("sample, review_flags, expected_error", [
    ("", [], "page 1"),
    (SAMPLE, [{"page": 1, "resolved": False, "issues": ["unsafe symbol"]}], "review is still pending"),
])
def test_preview_sample_failures_remain_failed(monkeypatch, sample, review_flags, expected_error):
    db = fake_db(preview(status="generating"))
    monkeypatch.setattr(server, "db", db)

    async def generate(*_args):
        book = preview(review_flags=review_flags)
        book["pages"][0]["image_base64"] = sample
        return {key: value for key, value in book.items() if key not in ("_id", "status")}

    monkeypatch.setattr(server, "generate_storybook", generate)
    asyncio.run(server._run_generation(BOOK_ID, story_input(), str(USER_ID)))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "failed"
    assert expected_error in stored["error"]
    assert not any(f["page"] > 1 for f in stored["review_flags"])
    assert all(not p["image_base64"] for p in stored["pages"][1:])


def test_paid_payment_races_atomically_schedule_one_completion(monkeypatch):
    db = fake_db(preview())
    db.payment_transactions = Collection({"session_id": "cs_paid", "payment_status": "pending"})
    db.orders = Collection({"_id": ORDER_ID, "session_id": "cs_paid", "storybook_id": str(BOOK_ID)})
    monkeypatch.setattr(payments, "db", db)
    monkeypatch.setattr(server, "db", db)
    calls = []

    async def complete(book_id):
        calls.append(book_id)

    monkeypatch.setattr(server, "_run_paid_generation", complete)

    async def run():
        await asyncio.gather(*[payments._mark_paid("cs_paid", "pi_paid") for _ in range(5)])
        await asyncio.sleep(0)
        await payments._mark_paid("cs_paid", "pi_paid")
        await asyncio.sleep(0)

    asyncio.run(run())
    assert calls == [BOOK_ID]
    book = db.storybooks.docs[0]
    assert book["is_paid"] is True and book["completion_started"] is True
    assert book["status"] == "generating"
    assert book["order_id"] == str(ORDER_ID)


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
    book = preview(is_paid=True, completion_started=True, status="generating")
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)

    async def image(prompt, *_args):
        return "" if prompt.endswith("2.") else SAMPLE

    async def review(_img):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_image", image)
    monkeypatch.setattr(story_service, "review_image", review)
    asyncio.run(server._run_paid_generation(BOOK_ID))
    stored = db.storybooks.docs[0]
    assert stored["status"] == "failed"
    assert stored["needs_review"] is True
    assert stored["pages"][0]["image_base64"] == SAMPLE
    assert "page 2" in stored["error"]
    assert any(f["page"] == 2 and not f["resolved"] for f in stored["review_flags"])


def test_preview_edits_are_literal_and_sync_input_without_regeneration(monkeypatch):
    book = preview(recipient_name="Grace.*", title="Grace.* is loved",
                   pages=[{"text": "Grace.* is joyful, not GraceXYZ.", "illustration_prompt": "Grace.*", "image_base64": SAMPLE}] * 20)
    book["generation_input"]["recipient_name"] = "Grace.*"
    db = fake_db(book)
    monkeypatch.setattr(server, "db", db)
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(
        {"recipient_name": "Hope", "occasion": "Graduation", "dedication": "For you",
         "closing_blessing": "Peace be with you", "back_cover_message": "Well done!"}),
        current={"_id": USER_ID}))
    assert result["recipient_name"] == "Hope"
    assert result["title"] == "Hope is loved"
    assert result["pages"][0]["text"] == "Hope is joyful, not GraceXYZ."
    assert result["pages"][0]["image_base64"] == SAMPLE
    assert result["dedication"] == "For you"
    assert result["closing_blessing"] == "Peace be with you"
    assert result["back_cover_message"] == "Well done!"
    assert result["generation_input"]["recipient_name"] == "Hope"
    assert result["generation_input"]["occasion"] == "Graduation"
    assert result["generation_input"]["back_cover_message"] == "Well done!"


@pytest.mark.parametrize("is_paid", [False, True])
def test_unchanged_ready_edits_succeed_before_print_claim(monkeypatch, is_paid):
    db = fake_db(preview(is_paid=is_paid, is_preview=not is_paid))
    monkeypatch.setattr(server, "db", db)
    result = asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest({"recipient_name": "Grace"}), current={"_id": USER_ID}))
    assert result["recipient_name"] == "Grace"
    assert result["metadata_revision"] == 1


@pytest.mark.parametrize("body", [
    {"recipient_name": "x" * 61}, {"recipient_name": " "}, {"occasion": "x" * 101}, {"occasion": ""},
    {"dedication": "x" * 301}, {"closing_blessing": "x" * 301}, {"back_cover_message": "x" * 301},
    {"is_paid": True}, {"recipient_name": None}, [],
])
def test_invalid_preview_edits_return_400(monkeypatch, body):
    monkeypatch.setattr(server, "db", fake_db(preview()))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.edit_preview(str(BOOK_ID), EditRequest(body), current={"_id": USER_ID}))
    assert exc.value.status_code == 400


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
    assert db.storybooks.docs[0]["is_preview"] is True
    assert db.storybooks.docs[0]["generation_input"]["page_count"] == 20
    assert db.users.docs[0]["preview_quota_count"] == 1


def test_quota_rolls_over_and_respects_configured_limit(monkeypatch):
    db = fake_db()
    db.users.docs[0].update(preview_quota_day="2000-01-01", preview_quota_count=99)
    monkeypatch.setattr(server, "db", db)
    monkeypatch.setattr(server, "MAX_STORYBOOKS_PER_DAY", 2)

    async def run():
        await server._claim_preview_quota(USER_ID)
        await server._claim_preview_quota(USER_ID)
        with pytest.raises(HTTPException) as exc:
            await server._claim_preview_quota(USER_ID)
        assert exc.value.status_code == 429

    asyncio.run(run())
    assert db.users.docs[0]["preview_quota_count"] == 2
    assert db.users.docs[0]["preview_quota_day"] == datetime.now(timezone.utc).date().isoformat()


def test_invalid_photo_does_not_consume_daily_quota(monkeypatch):
    db = fake_db()
    monkeypatch.setattr(server, "db", db)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(server.create_storybook(story_input(photo_ids=[str(ORDER_ID)], photo_consent=True), current={"_id": USER_ID}))
    assert exc.value.status_code == 404
    assert "preview_quota_count" not in db.users.docs[0]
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
    public = server._public_book(preview(), {"name": "Sender"})
    assert "generation_input" not in public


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
