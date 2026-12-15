import asyncio
import base64
import io
import logging
import os
import re
import secrets
import uuid

from bson import ObjectId
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from PIL import Image, ImageOps
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from starlette.middleware.cors import CORSMiddleware

load_dotenv()

from admin import admin_router  # noqa: E402
from auth import auth_router, get_current_user, seed_admin  # noqa: E402
from config import configured_frontend_origins  # noqa: E402
from database import client, db  # noqa: E402
from models import ContactInput, CreateStoryInput, Photo, PhotoMetadata, PreviewEditInput, ShareInput, Storybook, utcnow_iso  # noqa: E402
from payments import payments_router  # noqa: E402
from pdf_service import build_pdf, build_zip  # noqa: E402
from print_orders import _cover_photo_ids, print_orders_router  # noqa: E402
from pricing import STORYBOOK_PAGE_COUNT, configured_pricing, public_pricing, tier_for_pages  # noqa: E402
from rpiprint_service import config_problems as rpi_config_problems, missing_webhook_env_vars as rpi_webhook_missing  # noqa: E402
from storage import APP_NAME, get_object, init_storage, put_object, scrub_object  # noqa: E402
from story_service import MAX_PAGE_WORDS, MIN_PAGE_WORDS, RefusalError, _bindi_policy, _bounded_edit_text, _count_words, _generate_image, _is_christian, complete_storybook, detect_photo_bindis, generate_storybook, regenerate_page_image, retry_failed_illustrations, review_image  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_storage()
    except Exception as exc:  # noqa: BLE001 — storage init can fail in test/dev without real credentials
        logger.warning("Storage init unavailable during startup (continuing): %s", exc)
    try:
        await _ping_database()
        await _initialize_database()
        app.state.database_available = True
        _start_completion_recovery()
    except PyMongoError as exc:
        app.state.database_available = False
        logger.warning("MongoDB unavailable during startup; starting in degraded mode: %s", exc)
    yield
    tasks = list(_bg_tasks)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    client.close()


app = FastAPI(title="Stories We Wrote API", lifespan=lifespan)
app.state.database_available = False
api_router = APIRouter(prefix="/api")
_bg_tasks = set()
MAX_PHOTOS = 5
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_CONCURRENT_GENERATIONS = 2
COMPLETION_LEASE_SECONDS = 90
COMPLETION_HEARTBEAT_SECONDS = 20
_completion_recovery_task = None
MAX_STORYBOOKS_PER_DAY = max(1, int(os.environ.get("MAX_STORYBOOKS_PER_DAY", "1")))
MAX_CONTACT_PER_HOUR = 5
DB_OPTIONAL_PATHS = {"/api", "/api/pricing", "/api/health", "/api/live", "/openapi.json"}
FALLBACK_IMAGE_DATA_URL = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Zk8kAAAAASUVORK5CYII="


def _client_ip(request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")


def _cors_origins() -> list[str]:
    return sorted(configured_frontend_origins())


def _database_optional_path(path: str) -> bool:
    normalized = path.rstrip("/") or "/"
    return normalized in DB_OPTIONAL_PATHS or normalized.startswith("/docs") or normalized.startswith("/redoc")


def _env_is_configured(*names: str) -> bool:
    return any((os.environ.get(name) or "").strip() for name in names)


def _missing_env_vars(*names: str) -> list[str]:
    return [name for name in names if not (os.environ.get(name) or "").strip()]


def _health_payload() -> dict:
    mongodb_configured = _env_is_configured("MONGO_URL", "MONGODB_URI")
    stripe_configured = _env_is_configured("STRIPE_SECRET_KEY")
    stripe_webhook_configured = _env_is_configured("STRIPE_WEBHOOK_SECRET")
    rpi_problems = rpi_config_problems()
    rpi_webhook_missing_vars = rpi_webhook_missing()
    from email_service import admin_email, is_configured as email_configured

    return {
        "status": "ok" if app.state.database_available else "degraded",
        "database": "available" if app.state.database_available else "unavailable",
        "integrations": {
            "mongodb": {
                "configured": mongodb_configured,
                "available": app.state.database_available,
                "missing": [] if mongodb_configured else ["MONGO_URL", "MONGODB_URI"],
            },
            "openai": {
                "configured": _env_is_configured("OPENAI_API_KEY"),
                "missing": _missing_env_vars("OPENAI_API_KEY"),
            },
            "stripe": {
                "configured": stripe_configured,
                "webhook_configured": stripe_webhook_configured,
                "ready": stripe_configured and stripe_webhook_configured,
                "missing": _missing_env_vars("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"),
            },
            "rpiprint": {
                "configured": not rpi_problems,
                "webhook_configured": not rpi_webhook_missing_vars,
                "ready": not rpi_problems and not rpi_webhook_missing_vars,
                "problems": rpi_problems,
                "webhook_missing": rpi_webhook_missing_vars,
            },
            "rpi_print": {
                "configured": not rpi_problems,
                "ready": not rpi_problems and not rpi_webhook_missing_vars,
            },
            "resend": {
                "configured": email_configured(),
                "ready": email_configured() and bool(admin_email()),
            },
        },
    }


async def _ping_database():
    return await client.admin.command("ping")


async def _initialize_database():
    await db.users.create_index("email", unique=True)
    await db.storybooks.create_index([
        ("is_paid", 1), ("is_preview", 1), ("status", 1), ("completion_lease_until", 1),
    ])
    await db.print_orders.create_index("orderId", unique=True)
    await db.print_orders.create_index("order_id", unique=True, sparse=True)
    await db.print_orders.create_index("customerId")
    await db.print_orders.create_index("customer_id")
    await db.print_orders.create_index("printfulOrderId")
    await db.print_orders.create_index("printful_order_id")
    await db.print_orders.create_index("printifyOrderId")
    await db.print_orders.create_index("printify_order_id")
    await db.print_orders.create_index("prodigiJobId")
    await db.print_orders.create_index("prodigi_job_id")
    await db.print_orders.create_index("rpiOrderId")
    await db.print_orders.create_index([("orderId", 1), ("customerId", 1)])
    await db.print_orders.create_index([("order_id", 1), ("customer_id", 1)])
    await seed_admin()


@app.middleware("http")
async def database_guard(request: Request, call_next):
    if request.method == "OPTIONS" or app.state.database_available or _database_optional_path(request.url.path):
        return await call_next(request)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database is temporarily unavailable. The server is running in degraded mode."},
    )


@api_router.get("/")
async def root():
    return {"message": "Stories We Wrote API"}


@api_router.get("/pricing")
async def pricing():
    return await configured_pricing(db) if app.state.database_available else public_pricing()


@api_router.get("/health")
async def health():
    return _health_payload()


@api_router.get("/live")
async def live():
    return {"status": "ok"}


@api_router.post("/contact", status_code=201)
async def contact(body: ContactInput, request: Request):
    ip = _client_ip(request)
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    recent = await db.contact_messages.count_documents({"ip": ip, "created_at": {"$gte": since}})
    if recent >= MAX_CONTACT_PER_HOUR:
        raise HTTPException(status_code=429, detail="You've sent several messages recently. Please try again later.")
    doc = {**body.model_dump(), "ip": ip, "read": False, "resolved": False, "created_at": utcnow_iso()}
    res = await db.contact_messages.insert_one(doc)
    from email_service import notify_support
    await notify_support(doc, str(res.inserted_id))
    return {"id": str(res.inserted_id), "ok": True}


# ---------- Photos ----------
def _shrink_photo(data: bytes) -> bytes:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    # Photos are also printed on the Storybook covers, so keep enough resolution for print.
    img.thumbnail((2048, 2048))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85, optimize=True)
    return out.getvalue()


@api_router.post("/photos", status_code=201)
async def upload_photo(file: UploadFile = File(...), current=Depends(get_current_user)):
    if (file.content_type or "") not in ("image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"):
        raise HTTPException(status_code=415, detail="Please upload a JPG, PNG, or WEBP photo")
    data = await file.read()
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="Each photo must be 5 MB or smaller")
    active = await db.photos.count_documents({"user_id": str(current["_id"]), "is_deleted": False, "storybook_id": None})
    if active >= MAX_PHOTOS:
        raise HTTPException(status_code=409, detail=f"You can attach up to {MAX_PHOTOS} photos per storybook")
    try:
        small = await asyncio.to_thread(_shrink_photo, data)
    except Exception:
        raise HTTPException(status_code=415, detail="That file doesn't look like a valid photo")
    path = f"{APP_NAME}/uploads/{current['_id']}/{uuid.uuid4()}.jpg"
    try:
        result = await asyncio.to_thread(put_object, path, small, "image/jpeg")
    except Exception as exc:  # noqa: BLE001
        logger.exception("photo upload failed")
        raise HTTPException(status_code=502, detail="Photo storage is temporarily unavailable. Please try again.")
    photo = Photo(user_id=str(current["_id"]), storage_path=result["path"], original_filename=file.filename or "",
                  size=result.get("size", len(small)))
    res = await db.photos.insert_one(photo.to_mongo())
    return {"id": str(res.inserted_id), "size": photo.size, "original_filename": photo.original_filename}


async def _owned_photo(photo_id: str, current) -> dict:
    try:
        doc = await db.photos.find_one({"_id": ObjectId(photo_id), "is_deleted": False})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid photo id")
    if not doc or doc.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Photo not found")
    return doc


@api_router.get("/photos/{photo_id}")
async def get_photo(photo_id: str, current=Depends(get_current_user)):
    doc = await _owned_photo(photo_id, current)
    data, ctype = await asyncio.to_thread(get_object, doc["storage_path"])
    return Response(data, media_type=ctype or "image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


async def _delete_photos(photo_docs: list[dict]):
    for doc in photo_docs:
        await asyncio.to_thread(scrub_object, doc["storage_path"])
        await db.photos.update_one({"_id": doc["_id"]}, {"$set": {"is_deleted": True, "deleted_at": utcnow_iso()}})


@api_router.delete("/photos/{photo_id}")
async def delete_photo(photo_id: str, current=Depends(get_current_user)):
    doc = await _owned_photo(photo_id, current)
    await _delete_photos([doc])
    return {"ok": True}


async def _delete_book_photos(book: dict):
    if not book.get("photo_ids") or book.get("photos_deleted_at"):
        return
    ids = [ObjectId(p) for p in book["photo_ids"] if ObjectId.is_valid(p)]
    docs = [d async for d in db.photos.find({"_id": {"$in": ids}, "is_deleted": False})]
    await _delete_photos(docs)
    await db.storybooks.update_one({"_id": book["_id"]}, {"$set": {"photos_deleted_at": utcnow_iso()}})


async def _load_refs(photo_ids: list[str], user_id: str) -> list[str]:
    refs = []
    for pid in photo_ids[:MAX_PHOTOS]:
        if not ObjectId.is_valid(pid):
            continue
        doc = await db.photos.find_one({"_id": ObjectId(pid), "user_id": user_id, "is_deleted": False})
        if not doc:
            continue
        try:
            data, _ = await asyncio.to_thread(get_object, doc["storage_path"])
            if data:
                refs.append(base64.b64encode(data).decode())
        except Exception as exc:  # noqa: BLE001
            logger.warning("could not load reference photo %s: %s", pid, exc)
    return refs


async def _load_cover_images(body: CreateStoryInput, user_id: str, refs: list[str]) -> dict:
    front_id, back_id = _cover_photo_ids(body.model_dump())
    refs_by_id = dict(zip(body.photo_ids, refs)) if len(body.photo_ids) == len(refs) else {}

    async def photo_ref_for(photo_id: str) -> str:
        if not photo_id:
            return ""
        photo_ref = refs_by_id.get(photo_id)
        if not photo_ref:
            loaded = await _load_refs([photo_id], user_id)
            photo_ref = loaded[0] if loaded else ""
        return photo_ref

    async def cover_image(photo_id: str, side: str) -> str:
        photo_ref = await photo_ref_for(photo_id)
        if not photo_ref:
            return ""
        bindi_policy = ""
        if not _is_christian(body.tradition) and not body.no_forehead_marks:
            meta_idx = body.photo_ids.index(photo_id) if photo_id in body.photo_ids else -1
            meta_entry = [body.photo_metadata[meta_idx]] if 0 <= meta_idx < len(body.photo_metadata) else None
            bindi_map = await detect_photo_bindis([photo_ref], meta_entry)
            bindi_policy = _bindi_policy(bindi_map, meta_entry)
        prompt = (
            f"Recreate the people in this photo as the {side} cover of a personalized children's storybook "
            f"for {body.occasion}. Keep every person's face, skin tone, hairstyle, pose and outfit clearly "
            "recognizable from the photo. Completely remove the original photo background and place them in a "
            "simple, warm, uncluttered storybook scene that matches the occasion. No text in the image."
        )
        illustrated = await _generate_image(
            prompt,
            body.art_style or "Soft Watercolor",
            [photo_ref],
            body.photo_notes,
            body.photo_metadata,
            christian=_is_christian(body.tradition),
            bindi_policy=bindi_policy,
        )
        return illustrated or f"data:image/jpeg;base64,{photo_ref}"

    front = await cover_image(front_id, "front")
    back = front if front_id == back_id else await cover_image(back_id, "back")
    return {"cover_image": front, "back_cover_image": back}


def _normalize_photo_metadata(photo_ids: list[str], photo_metadata: list[PhotoMetadata]) -> list[PhotoMetadata]:
    if not photo_metadata:
        return []
    by_photo_id = {
        (meta.photo_id or "").strip(): meta
        for meta in photo_metadata
        if (meta.photo_id or "").strip()
    }
    ordered = []
    for idx, photo_id in enumerate(photo_ids[:MAX_PHOTOS]):
        meta = by_photo_id.get(photo_id)
        if meta is None and idx < len(photo_metadata):
            candidate = photo_metadata[idx]
            candidate_photo_id = (candidate.photo_id or "").strip()
            if not candidate_photo_id or candidate_photo_id == photo_id:
                meta = candidate
        if meta is None:
            continue
        ordered.append(
            PhotoMetadata(
                photo_id=photo_id,
                person_name=(meta.person_name or "").strip(),
                role=(meta.role or "").strip(),
                description=(meta.description or "").strip(),
            )
        )
    return ordered


def _missing_image_slots(book: dict) -> list[int]:
    missing: list[int] = []
    photo_covers = bool(book.get("generation_input") or book.get("is_preview") or book.get("photo_ids") or book.get("front_cover_photo_id"))
    if not photo_covers and not (book.get("cover_image") or "").strip():
        missing.append(0)
    pages = book.get("pages") or []
    for idx, page in enumerate(pages, start=1):
        if not (page.get("image_base64") or "").strip():
            missing.append(idx)
    return missing


def _image_failure_error(missing_slots: list[int], paid: bool = False) -> str:
    if not missing_slots:
        return ""
    labels = ["cover" if idx == 0 else f"page {idx}" for idx in missing_slots]
    if len(labels) == 1:
        targets = labels[0]
    elif len(labels) == 2:
        targets = f"{labels[0]} and {labels[1]}"
    else:
        targets = f"{', '.join(labels[:-1])}, and {labels[-1]}"
    next_step = (
        "Please contact support to complete your paid storybook; you do not need to create or purchase another book."
        if paid else "Please retry illustration generation; your story and details are kept, and no new preview is used."
    )
    return f"Illustration generation failed for {targets}. {next_step}"


def _has_unresolved_review_flags(book: dict) -> bool:
    flags = [flag for flag in (book.get("review_flags") or []) if isinstance(flag, dict)]
    if flags:
        return any(not flag.get("resolved", True) for flag in flags)
    return bool(book.get("needs_review"))


def _merge_missing_image_flags(existing_flags: list[dict], missing_slots: list[int]) -> list[dict]:
    flags = list(existing_flags or [])
    for idx in missing_slots:
        page_flags = [f for f in flags if isinstance(f.get("page"), int) and f.get("page") == idx]
        if any(not f.get("resolved", True) for f in page_flags):
            continue
        flags.append({"page": idx, "issues": ["generation failed"], "regenerated": False, "resolved": False})
    return flags


def _apply_fallback_images(book: dict, missing_slots: list[int]) -> dict:
    if not missing_slots:
        return book
    patched = {**book}
    pages = [dict(page) for page in (patched.get("pages") or [])]
    patched["pages"] = pages
    for idx in missing_slots:
        if idx == 0:
            patched["cover_image"] = FALLBACK_IMAGE_DATA_URL
            continue
        page_idx = idx - 1
        if 0 <= page_idx < len(pages):
            pages[page_idx]["image_base64"] = FALLBACK_IMAGE_DATA_URL
    return patched


async def _coerce_ready_without_images(doc: dict) -> dict:
    if doc.get("status") != "ready":
        return doc
    missing_slots = _missing_image_slots(doc)
    # Legacy partial books intentionally lack later images; new books validate every image.
    if doc.get("is_preview"):
        missing_slots = [slot for slot in missing_slots if slot <= 1]
    if not missing_slots:
        return doc
    patched = _apply_fallback_images(doc, missing_slots)
    review_flags = _merge_missing_image_flags(doc.get("review_flags", []), missing_slots)
    error = _image_failure_error(missing_slots, paid=bool(doc.get("is_paid")))
    await db.storybooks.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "cover_image": patched.get("cover_image", ""),
                "pages": patched.get("pages", []),
                "status": "failed",
                "error": error,
                "review_flags": review_flags,
                "needs_review": True,
            }
        },
    )
    doc.update({
        "cover_image": patched.get("cover_image", ""),
        "pages": patched.get("pages", []),
        "status": "failed",
        "error": error,
        "review_flags": review_flags,
        "needs_review": True,
    })
    return doc


class _CompletionStopped(Exception):
    pass


def _completion_write_query(book_id: ObjectId, token: str) -> dict:
    return {
        "_id": book_id, "completion_token": token, "is_paid": True, "status": "generating",
        "completion_lease_until": {"$gt": utcnow_iso()},
    }


async def _save_generation(book_id: ObjectId, data: dict, token: str | None = None):
    query = _completion_write_query(book_id, token) if token else {"_id": book_id}
    update = {"$set": data}
    if token:
        update["$unset"] = {"completion_token": "", "completion_lease_until": ""}
    try:
        result = await db.storybooks.update_one(query, update)
    except PyMongoError as exc:
        if token:
            raise _CompletionStopped from exc
        raise
    if token and not result.matched_count:
        raise _CompletionStopped


async def _checkpoint_paid_page(book_id: ObjectId, token: str, number: int, page: dict, flags: list[dict]):
    valid = bool(page.get("image_base64")) and not any(not flag.get("resolved", True) for flag in flags)
    data = {
        f"pages.{number - 1}.image_base64": page.get("image_base64") or FALLBACK_IMAGE_DATA_URL,
        f"pages.{number - 1}.image_reviewed": valid,
    }
    update = {"$set": data}
    if flags:
        update["$push"] = {"review_flags": {"$each": flags}}
    if not valid:
        data.update({
            "status": "failed", "needs_review": True,
            "error": _image_failure_error([number], paid=True) if not page.get("image_base64") else
                     "Illustration review is still pending for your paid storybook. Please contact support; no new purchase is needed.",
        })
        update["$unset"] = {"completion_token": "", "completion_lease_until": ""}
    try:
        result = await db.storybooks.update_one(_completion_write_query(book_id, token), update)
    except PyMongoError as exc:
        raise _CompletionStopped from exc
    if not result.matched_count or not valid:
        raise _CompletionStopped


async def _run_generation(
    book_id: ObjectId, body: CreateStoryInput, user_id: str,
    paid_book: dict | None = None, completion_token: str | None = None,
    retry_book: dict | None = None,
):
    if paid_book and not completion_token:
        return
    try:
        refs = await _load_refs(body.photo_ids, user_id) if body.photo_ids else []
        if paid_book:
            async def checkpoint(number, page, flags):
                await _checkpoint_paid_page(book_id, completion_token, number, page, flags)

            generated = await complete_storybook(paid_book, body, refs, on_page_ready=checkpoint)
        elif retry_book:
            generated = await retry_failed_illustrations(retry_book, body, refs, _retryable_page_numbers(retry_book))
        else:
            generated = await generate_storybook(body, refs, preview_only=True)
        covers = await _load_cover_images(body, user_id, refs)
        if retry_book:
            covers = {key: value or retry_book.get(key, "") for key, value in covers.items()}
        generated.update(covers)
        missing_slots = _missing_image_slots({"generation_input": body.model_dump(), **(paid_book or {}), **generated})
        if missing_slots:
            patched = _apply_fallback_images(generated, missing_slots)
            review_flags = _merge_missing_image_flags(generated.get("review_flags", []), missing_slots)
            await _save_generation(
                book_id, {
                    **patched,
                    "review_flags": review_flags,
                    "needs_review": True,
                    "status": "failed",
                    "error": _image_failure_error(missing_slots, paid=bool(paid_book)),
                }, completion_token,
            )
            return
        if _has_unresolved_review_flags(generated):
            await _save_generation(
                book_id, {
                    **generated,
                    "status": "failed",
                    "error": (
                        "Illustration review is still pending for your paid storybook. Please contact support; no new purchase is needed."
                        if paid_book else
                        "Illustration review is still pending for one or more images. Please retry illustration generation; your story and details are kept, and no new preview is used."
                    ),
                }, completion_token,
            )
            return
        await _save_generation(book_id, {**generated, "status": "ready", "error": ""}, completion_token)
    except _CompletionStopped:
        return
    except RefusalError as exc:
        error = "Your paid storybook could not be completed safely. Please contact support; no new purchase is needed." if paid_book else exc.message
        await _save_generation(book_id, {"status": "failed" if paid_book else "refused", "error": error}, completion_token)
    except Exception as exc:  # noqa: BLE001
        logger.exception("story generation failed")
        msg = (
            "We could not complete your paid storybook. Please contact support; no new purchase is needed."
            if paid_book else "Our story engine is temporarily unavailable. Please try again a little later."
        )
        await _save_generation(book_id, {"status": "failed", "error": msg}, completion_token)


def _retryable_page_numbers(book: dict) -> list[int]:
    pages = book.get("pages") or []
    numbers = {
        idx for idx, page in enumerate(pages, start=1)
        if (page.get("image_base64") or "").strip() in ("", FALLBACK_IMAGE_DATA_URL)
    }
    numbers.update(
        flag["page"] for flag in (book.get("review_flags") or [])
        if isinstance(flag, dict) and isinstance(flag.get("page"), int)
        and 1 <= flag["page"] <= len(pages) and not flag.get("resolved", True)
    )
    return sorted(numbers)


async def _completion_heartbeat(book_id: ObjectId, token: str, worker):
    while True:
        await asyncio.sleep(COMPLETION_HEARTBEAT_SECONDS)
        try:
            result = await db.storybooks.update_one(
                _completion_write_query(book_id, token),
                {"$set": {"completion_lease_until": (
                    datetime.now(timezone.utc) + timedelta(seconds=COMPLETION_LEASE_SECONDS)
                ).isoformat()}},
            )
            if result.matched_count:
                continue
        except PyMongoError:
            logger.warning("paid generation lease heartbeat failed for %s", book_id)
        worker.cancel()
        return


async def _run_paid_generation(book_id: ObjectId, token: str):
    heartbeat = asyncio.create_task(_completion_heartbeat(book_id, token, asyncio.current_task()))
    try:
        book = await db.storybooks.find_one(_completion_write_query(book_id, token))
        if not book:
            return
        body = CreateStoryInput.model_validate(book["generation_input"])
        await _run_generation(book_id, body, book["user_id"], paid_book=book, completion_token=token)
    except _CompletionStopped:
        return
    except Exception:
        logger.exception("paid completion could not start")
        try:
            await _save_generation(book_id, {"status": "failed", "error": "Could not complete your paid storybook. Please contact support."}, token)
        except _CompletionStopped:
            pass
    finally:
        heartbeat.cancel()
        await asyncio.gather(heartbeat, return_exceptions=True)


def _recoverable_completion_query() -> dict:
    return {
        "is_paid": True, "is_preview": True, "status": {"$in": ["ready", "generating"]},
        "$or": [
            {"completion_lease_until": None},
            {"completion_lease_until": {"$lte": utcnow_iso()}},
        ],
    }


async def schedule_paid_completion(book_id: ObjectId):
    token = uuid.uuid4().hex
    claimed = await db.storybooks.find_one_and_update(
        {"_id": book_id, **_recoverable_completion_query()},
        {"$set": {
            "completion_started": True, "completion_token": token,
            "completion_lease_until": (
                datetime.now(timezone.utc) + timedelta(seconds=COMPLETION_LEASE_SECONDS)
            ).isoformat(),
            "status": "generating", "error": "",
        }},
        return_document=ReturnDocument.AFTER,
    )
    if claimed:
        task = asyncio.create_task(_run_paid_generation(book_id, token))
        _bg_tasks.add(task)
        task.add_done_callback(_bg_tasks.discard)
    return claimed


async def recover_paid_completions():
    async for book in db.storybooks.find(_recoverable_completion_query()).limit(20):
        await schedule_paid_completion(book["_id"])


async def _completion_recovery_loop():
    while True:
        await asyncio.sleep(COMPLETION_HEARTBEAT_SECONDS)
        try:
            await recover_paid_completions()
        except Exception:
            logger.exception("paid completion recovery will retry")


def _start_completion_recovery():
    global _completion_recovery_task
    if _completion_recovery_task is None or _completion_recovery_task.done():
        _completion_recovery_task = asyncio.create_task(_completion_recovery_loop())
        _bg_tasks.add(_completion_recovery_task)
        _completion_recovery_task.add_done_callback(_bg_tasks.discard)


async def _claim_preview_quota(user_id: ObjectId):
    now = datetime.now(timezone.utc)
    recent_claims = {"$filter": {
        "input": {"$ifNull": ["$preview_quota_claims", []]},
        "as": "claim",
        "cond": {"$gt": ["$$claim", (now - timedelta(hours=24)).isoformat()]},
    }}
    claimed = await db.users.find_one_and_update(
        {"_id": user_id, "$expr": {"$lt": [{"$size": recent_claims}, MAX_STORYBOOKS_PER_DAY]}},
        [{"$set": {
            "preview_quota_claims": {"$concatArrays": [recent_claims, [now.isoformat()]]},
        }}],
    )
    if not claimed:
        raise HTTPException(status_code=429, detail=f"You can create up to {MAX_STORYBOOKS_PER_DAY} storybook previews per day. Please come back tomorrow.")


@api_router.post("/storybooks", status_code=202)
async def create_storybook(body: CreateStoryInput, current=Depends(get_current_user)):
    if body.page_count != STORYBOOK_PAGE_COUNT:
        raise HTTPException(status_code=422, detail=f"Storybooks have exactly {STORYBOOK_PAGE_COUNT} pages")
    if body.photo_ids and not body.photo_consent:
        raise HTTPException(status_code=422, detail="Please confirm you have permission to use the photos")
    for cover_photo_id in (body.front_cover_photo_id, body.back_cover_photo_id):
        if cover_photo_id and cover_photo_id not in body.photo_ids[:MAX_PHOTOS]:
            raise HTTPException(status_code=422, detail="Cover photos must be chosen from your uploaded photos")
    uid = str(current["_id"])
    generating = await db.storybooks.count_documents({"user_id": uid, "status": "generating"})
    if generating >= MAX_CONCURRENT_GENERATIONS:
        raise HTTPException(status_code=429, detail="You already have storybooks being created. Please wait for them to finish.")
    tier = tier_for_pages(body.page_count)
    limited_photo_ids = body.photo_ids[:MAX_PHOTOS]
    normalized_photo_metadata = _normalize_photo_metadata(limited_photo_ids, body.photo_metadata)
    for photo_id in limited_photo_ids:
        photo = await _owned_photo(photo_id, current)
        if photo.get("storybook_id"):
            raise HTTPException(status_code=409, detail="This photo is already attached to a storybook")
    await _claim_preview_quota(current["_id"])
    generation_input = body.model_copy(update={
        "photo_ids": limited_photo_ids,
        "photo_metadata": normalized_photo_metadata,
        "custom_prayer_request": (body.custom_prayer_request or "").strip(),
        "back_cover_message": " ".join(body.back_cover_message.split()),
    })
    book = Storybook(
        user_id=str(current["_id"]),
        title=f"A story for {body.recipient_name}",
        recipient_name=body.recipient_name,
        occasion=body.occasion,
        tradition=body.tradition,
        values=body.values,
        tone=body.tone,
        art_style=body.art_style,
        bible_verse=body.bible_verse,
        bible_reference=body.bible_reference,
        page_count=body.page_count,
        tier_id=tier["id"],
        photo_ids=limited_photo_ids,
        photo_notes=body.photo_notes,
        photo_metadata=normalized_photo_metadata,
        front_cover_photo_id=body.front_cover_photo_id,
        back_cover_photo_id=body.back_cover_photo_id,
        back_cover_message=" ".join(body.back_cover_message.split()),
        custom_prayer_request=(body.custom_prayer_request or "").strip(),
        status="generating",
        is_preview=False,
        generation_input=generation_input.model_dump(),
    )
    result = await db.storybooks.insert_one(book.to_mongo())
    book.id = str(result.inserted_id)
    if limited_photo_ids:
        ids = [ObjectId(p) for p in limited_photo_ids if ObjectId.is_valid(p)]
        await db.photos.update_many({"_id": {"$in": ids}, "user_id": str(current["_id"])}, {"$set": {"storybook_id": book.id}})
    # The Storybook is a single fixed product; the paid custom prayer add-on is no longer offered.
    task = asyncio.create_task(_run_generation(result.inserted_id, generation_input, str(current["_id"])))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)
    return book.model_dump(by_alias=False)


@api_router.get("/storybooks")
async def list_storybooks(current=Depends(get_current_user)):
    cursor = db.storybooks.find(
        {"user_id": str(current["_id"])},
        {"pages": 0},
    ).sort("created_at", -1)
    items = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        items.append(doc)
    return items


async def _owned_book(book_id: str, current) -> dict:
    try:
        doc = await db.storybooks.find_one({"_id": ObjectId(book_id)})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid storybook id")
    if not doc or doc.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Storybook not found")
    return doc


@api_router.put("/storybooks/{book_id}/preview-edit")
async def edit_preview(book_id: str, body: PreviewEditInput, current=Depends(get_current_user)):
    book = await _owned_book(book_id, current)
    edits = body.model_dump(exclude_unset=True)
    if book.get("status") not in ("ready", "paid") or book.get("print_order_placed") or book.get("print_order_id"):
        raise HTTPException(status_code=409, detail="Only a ready or paid storybook can be edited before print approval")
    updates = dict(edits)
    if "occasion" in edits and edits["occasion"] != book.get("occasion") and "back_cover_message" not in edits:
        updates["back_cover_message"] = edits["occasion"]
    old_name, new_name = book.get("recipient_name", ""), edits.get("recipient_name", "")
    if new_name and old_name and new_name != old_name:
        for field in ("title", "subtitle", "dedication", "closing_blessing", "custom_prayer"):
            if field not in updates and isinstance(book.get(field), str):
                updates[field] = book[field].replace(old_name, new_name)
                if field in ("dedication", "closing_blessing"):
                    updates[field] = _bounded_edit_text(updates[field])
        renamed_pages = [
            {**page, "text": page.get("text", "").replace(old_name, new_name),
             "illustration_prompt": page.get("illustration_prompt", "").replace(old_name, new_name)}
            for page in book.get("pages", [])
        ]
        # Preserve the approved narrative rather than resize it for a changed display name.
        if all(MIN_PAGE_WORDS <= _count_words(page["text"]) <= MAX_PAGE_WORDS for page in renamed_pages):
            updates["pages"] = renamed_pages
    if book.get("generation_input"):
        generation_input = dict(book["generation_input"])
        for field in ("recipient_name", "occasion", "back_cover_message"):
            if field in updates:
                generation_input[field] = updates[field]
        updates["generation_input"] = CreateStoryInput.model_validate(generation_input).model_dump()
    revision = book.get("metadata_revision", 0)
    query = {"_id": book["_id"], "user_id": str(current["_id"]), "status": book["status"], "print_order_placed": {"$ne": True},
             "print_order_id": {"$in": [None, ""]}}
    if revision:
        query["metadata_revision"] = revision
    else:
        query["metadata_revision"] = {"$in": [None, 0]}
    result = await db.storybooks.update_one(query, {"$set": updates, "$inc": {"metadata_revision": 1}})
    if not result.matched_count:
        raise HTTPException(status_code=409, detail="This storybook changed or was approved for print. Please refresh.")
    book.update(updates)
    book["metadata_revision"] = revision + 1
    book["id"] = str(book.pop("_id"))
    return book


@api_router.get("/storybooks/{book_id}")
async def get_storybook(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    if doc.get("is_paid") and doc.get("is_preview") and doc.get("status") in ("ready", "generating"):
        claimed = await schedule_paid_completion(doc["_id"])
        if claimed:
            doc = claimed
    doc = await _coerce_ready_without_images(doc)
    book = Storybook.from_mongo(doc)
    return book.model_dump(by_alias=False)


@api_router.post("/storybooks/{book_id}/retry-generation", status_code=202)
async def retry_storybook_generation(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    uid = str(current["_id"])
    if doc.get("is_paid"):
        raise HTTPException(status_code=409, detail="Paid storybooks are completed by our support team. Please contact support; no new purchase is needed.")
    if doc.get("status") != "failed" or not doc.get("needs_review"):
        raise HTTPException(status_code=409, detail="Only storybooks with failed illustrations can be retried")
    if not doc.get("generation_input") or not _retryable_page_numbers(doc):
        raise HTTPException(status_code=409, detail="This storybook can't be retried. Please contact support for help.")
    generating = await db.storybooks.count_documents({"user_id": uid, "status": "generating"})
    if generating >= MAX_CONCURRENT_GENERATIONS:
        raise HTTPException(status_code=429, detail="You already have storybooks being created. Please wait for them to finish.")
    # Retries reuse the same book, so no preview quota is claimed and no payment is required.
    claimed = await db.storybooks.find_one_and_update(
        {"_id": doc["_id"], "user_id": uid, "status": "failed", "needs_review": True, "is_paid": {"$ne": True}},
        {"$set": {"status": "generating", "error": ""}},
        return_document=ReturnDocument.AFTER,
    )
    if not claimed:
        raise HTTPException(status_code=409, detail="This storybook changed. Please refresh and try again.")
    logger.info("retry generation initiated for book %s", book_id)
    body = CreateStoryInput.model_validate(claimed["generation_input"])
    task = asyncio.create_task(_run_generation(claimed["_id"], body, uid, retry_book=claimed))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)
    return Storybook.from_mongo(claimed).model_dump(by_alias=False)


MAX_REPAINTS_PER_BOOK = 5


async def _run_repaint(book_id, page_index: int):
    try:
        doc = await db.storybooks.find_one({"_id": book_id})
        if not doc:
            return
        refs = await _load_refs(doc.get("photo_ids", []), str(doc["user_id"]))
        image, review = await regenerate_page_image(doc, page_index, refs)
        updates: dict = {}
        flags = [f for f in doc.get("review_flags", []) if f.get("page") != page_index]
        if image and review.get("ok", True):
            if page_index == 0:
                updates["cover_image"] = image
            else:
                updates[f"pages.{page_index - 1}.image_base64"] = image
        else:
            flags.append({"page": page_index, "issues": review.get("issues", ["generation failed"]), "regenerated": bool(image), "resolved": False})
        updates["review_flags"] = flags
        unresolved = any(not f.get("resolved", True) for f in flags)
        updates["needs_review"] = unresolved
        if doc.get("status") == "failed" and not unresolved:
            updates["status"] = "ready"
            updates["error"] = ""
        await db.storybooks.update_one({"_id": book_id}, {"$set": updates, "$unset": {"repainting_page": ""}})
        logger.info("repaint finished for book %s page %s (ok=%s)", book_id, page_index, bool(image and review.get("ok", True)))
    except Exception as exc:  # noqa: BLE001
        logger.warning("repaint failed for book %s page %s: %s", book_id, page_index, str(exc)[:150])
        await db.storybooks.update_one({"_id": book_id}, {"$unset": {"repainting_page": ""}})


@api_router.post("/storybooks/{book_id}/pages/{page_index}/repaint", status_code=202)
async def repaint_storybook_page(book_id: str, page_index: int, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    if doc.get("is_paid"):
        raise HTTPException(status_code=409, detail="Paid storybooks are completed by our support team. Please contact support.")
    if doc.get("status") == "generating" or doc.get("repainting_page") is not None:
        raise HTTPException(status_code=429, detail="Please wait for the current illustration work to finish.")
    if page_index < 0 or page_index > len(doc.get("pages", [])):
        raise HTTPException(status_code=422, detail="Unknown page.")
    if int(doc.get("repaint_count", 0)) >= MAX_REPAINTS_PER_BOOK:
        raise HTTPException(status_code=429, detail=f"This book has reached its {MAX_REPAINTS_PER_BOOK} repaint limit. Please contact support for more changes.")
    claimed = await db.storybooks.find_one_and_update(
        {"_id": doc["_id"], "repainting_page": None},
        {"$set": {"repainting_page": page_index}, "$inc": {"repaint_count": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if not claimed:
        claimed = await db.storybooks.find_one_and_update(
            {"_id": doc["_id"], "repainting_page": {"$exists": False}},
            {"$set": {"repainting_page": page_index}, "$inc": {"repaint_count": 1}},
            return_document=ReturnDocument.AFTER,
        )
    if not claimed:
        raise HTTPException(status_code=409, detail="Another repaint is already running. Please wait.")
    task = asyncio.create_task(_run_repaint(claimed["_id"], page_index))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)

async def _run_recheck(book_id, previous_status: str):
    try:
        doc = await db.storybooks.find_one({"_id": book_id})
        if not doc:
            return
        refs = await _load_refs(doc.get("photo_ids", []), str(doc["user_id"]))
        christian = _is_christian(doc.get("tradition", "Christian"))
        bindi_policy = ""
        if not christian and refs and not (doc.get("generation_input") or {}).get("no_forehead_marks"):
            bindi_map = await detect_photo_bindis(refs, doc.get("photo_metadata", []))
            bindi_policy = _bindi_policy(bindi_map, doc.get("photo_metadata", []))

        flags = [f for f in doc.get("review_flags", [])]
        bad: list[int] = []

        async def _skip():
            return None

        jobs = []
        jobs.append(review_image(doc.get("cover_image", ""), christian=christian, bindi_allow=bindi_policy) if doc.get("cover_image") else _skip())
        for p in doc.get("pages", []):
            jobs.append(review_image(p.get("image_base64", ""), christian=christian, bindi_allow=bindi_policy) if p.get("image_base64") else _skip())
        results = await asyncio.gather(*jobs)
        for pn, rev in enumerate(results):
            if rev is not None and not rev.get("ok", True):
                bad.append(pn)

        for pn in bad:
            resolved_page = False
            review = {"ok": False, "issues": ["generation failed"]}
            image = ""
            for _attempt in range(3):
                image, review = await regenerate_page_image(doc, pn, refs)
                if image and review.get("ok", True):
                    resolved_page = True
                    break
            flags = [f for f in flags if f.get("page") != pn]
            if resolved_page:
                if pn == 0:
                    await db.storybooks.update_one({"_id": book_id}, {"$set": {"cover_image": image}})
                else:
                    await db.storybooks.update_one({"_id": book_id}, {"$set": {f"pages.{pn - 1}.image_base64": image}})
            else:
                flags.append({"page": pn, "issues": review.get("issues", ["generation failed"]), "regenerated": bool(image), "resolved": False})

        unresolved = any(not f.get("resolved", True) for f in flags)
        await db.storybooks.update_one({"_id": book_id}, {"$set": {
            "review_flags": flags,
            "needs_review": unresolved,
            "status": "ready" if not unresolved else "failed",
            "error": "" if not unresolved else "Some illustrations still need a touch-up — press Re-check again or repaint the page.",
        }})
        logger.info("recheck finished for book %s: %d pages repainted, unresolved=%s", book_id, len(bad), unresolved)
    except Exception as exc:  # noqa: BLE001
        logger.warning("recheck failed for book %s: %s", book_id, str(exc)[:150])
        await db.storybooks.update_one({"_id": book_id}, {"$set": {"status": previous_status}})


@api_router.post("/storybooks/{book_id}/recheck-illustrations", status_code=202)
async def recheck_illustrations(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    if doc.get("is_paid"):
        raise HTTPException(status_code=409, detail="Paid storybooks are completed by our support team. Please contact support.")
    if doc.get("status") == "generating" or doc.get("repainting_page") is not None:
        raise HTTPException(status_code=429, detail="Please wait for the current illustration work to finish.")
    claimed = await db.storybooks.find_one_and_update(
        {"_id": doc["_id"], "status": doc.get("status"), "repainting_page": None},
        {"$set": {"status": "generating"}},
        return_document=ReturnDocument.AFTER,
    )
    if not claimed:
        raise HTTPException(status_code=409, detail="Another illustration job is already running. Please wait.")
    task = asyncio.create_task(_run_recheck(claimed["_id"], doc.get("status", "ready")))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)
    return {"ok": True}

    return {"ok": True, "repaints_used": claimed.get("repaint_count", 1), "repaints_limit": MAX_REPAINTS_PER_BOOK}


@api_router.get("/storybooks/{book_id}/download")
async def download_storybook(book_id: str, format: str = "pdf", current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    if doc.get("status", "ready") != "ready" or doc.get("is_preview"):
        raise HTTPException(status_code=409, detail="Storybook is not ready yet")
    if not doc.get("is_paid"):
        raise HTTPException(status_code=402, detail="Please complete payment for your printed storybook")
    pdf = await asyncio.to_thread(build_pdf, doc)
    slug = re.sub(r"[^a-z0-9]+", "-", doc.get("title", "storybook").lower()).strip("-") or "storybook"
    if format == "zip":
        data = await asyncio.to_thread(build_zip, doc, pdf)
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{slug}.zip"'})
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'})


# ---------- Gift sharing ----------
def _public_book(doc: dict, owner: dict | None) -> dict:
    book = Storybook.from_mongo(doc).model_dump(by_alias=False)
    for k in ("user_id", "photo_ids", "photo_notes", "photo_metadata", "photos_deleted_at", "custom_prayer_request", "generation_input", "completion_started", "completion_token", "completion_lease_until", "metadata_revision", "approved_for_print", "approved_at", "approved_by", "print_order_placed", "print_order_id", "paid_at", "share_token", "share_enabled", "order_id", "error", "review_flags", "needs_review", "cover_prompt", "front_cover_photo_id", "back_cover_photo_id"):
        book.pop(k, None)
    book["sender_name"] = (owner or {}).get("name", "").split(" ")[0] if owner else ""
    return book


@api_router.post("/storybooks/{book_id}/share")
async def share_storybook(book_id: str, body: ShareInput, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    if not doc.get("is_paid"):
        raise HTTPException(status_code=402, detail="Please complete payment for your printed storybook before sharing it")
    if doc.get("status", "ready") != "ready" or doc.get("is_preview"):
        raise HTTPException(status_code=409, detail="Please wait for your completed storybook before sharing it")
    token = doc.get("share_token") or secrets.token_urlsafe(18)
    updated = await db.storybooks.update_one(
        {"_id": doc["_id"], "user_id": str(current["_id"]), "is_paid": True,
         "status": "ready", "is_preview": {"$ne": True}},
        {"$set": {"share_token": token, "share_message": body.message.strip(), "share_enabled": True, "shared_at": utcnow_iso()}},
    )
    if not updated.matched_count:
        raise HTTPException(status_code=409, detail="This storybook changed. Please refresh before sharing it")
    return {"share_token": token, "share_path": f"/gift/{token}", "share_message": body.message.strip(), "share_enabled": True}


@api_router.delete("/storybooks/{book_id}/share")
async def unshare_storybook(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    await db.storybooks.update_one({"_id": doc["_id"]}, {"$set": {"share_enabled": False}})
    return {"ok": True, "share_enabled": False}


@api_router.get("/shared/{token}")
async def get_shared(token: str):
    doc = await db.storybooks.find_one({"share_token": token, "share_enabled": True, "is_paid": True,
                                      "status": "ready", "is_preview": {"$ne": True}})
    if not doc:
        raise HTTPException(status_code=404, detail="This gift link is no longer available")
    owner = await db.users.find_one({"_id": ObjectId(doc["user_id"])}) if ObjectId.is_valid(doc.get("user_id", "")) else None
    return _public_book(doc, owner)


@api_router.delete("/storybooks/{book_id}")
async def delete_storybook(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    await _delete_book_photos(doc)
    await db.storybooks.delete_one({"_id": doc["_id"]})
    return {"ok": True}


app.include_router(auth_router)
app.include_router(payments_router)
app.include_router(print_orders_router)
app.include_router(admin_router)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)
