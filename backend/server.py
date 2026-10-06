import asyncio
import base64
import io
import logging
import os
import re
import secrets
import uuid
from typing import Annotated
from pathlib import Path
import tempfile

from bson import ObjectId
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, ImageOps
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from starlette.middleware.cors import CORSMiddleware
from starlette.background import BackgroundTask

load_dotenv()

from admin import admin_router  # noqa: E402
from auth import auth_router, get_current_user, seed_admin  # noqa: E402
from config import configured_frontend_origins  # noqa: E402
from database import client, db  # noqa: E402
from models import ContactInput, CreateStoryInput, Photo, PhotoMetadata, PreviewEditInput, ShareInput, Storybook, utcnow_iso  # noqa: E402
from payments import payments_router  # noqa: E402
from pdf_service import build_pdf, build_zip, build_download_files, output_directory, remove_output  # noqa: E402
from print_orders import _cover_photo_ids, print_orders_router  # noqa: E402
from pricing import STORYBOOK_PAGE_COUNT, configured_pricing, public_pricing, tier_for_pages  # noqa: E402
from rpiprint_service import config_problems as rpi_config_problems, missing_webhook_env_vars as rpi_webhook_missing  # noqa: E402
from storage import APP_NAME, get_object, init_storage, put_object, scrub_object  # noqa: E402
from story_service import MAX_PAGE_WORDS, MIN_PAGE_WORDS, RefusalError, _bounded_edit_text, _count_words, close_openai_client, complete_storybook, generate_storybook  # noqa: E402
from image_assets import asset_urls, checked_image, decode_image, persist_image  # noqa: E402
from resource_limits import BodyLimitMiddleware, LIMITS, acquire, budget, heartbeat, release, renew, run_blocking  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
_runtime_directory = Path(__file__).resolve().parent / ".runtime"
_runtime_directory.mkdir(exist_ok=True, mode=0o700)
# Multipart's rolled-over SpooledTemporaryFiles must stay on application storage.
tempfile.tempdir = str(_runtime_directory)

app = FastAPI(title="Stories We Wrote API")
app.state.database_available = True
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
    await db.storybooks.create_index([("status", 1), ("generation_state", 1), ("completion_lease_until", 1)])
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
    with checked_image(data) as source:
        source.thumbnail((2048, 2048))
        with ImageOps.exif_transpose(source).convert("RGB") as img:
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=85, optimize=True)
            return out.getvalue()


@api_router.post("/photos", status_code=201)
async def upload_photo(request: Request, file: UploadFile = File(...), current=Depends(get_current_user)):
    if request.scope.get("upload_budget"):
        return await _upload_photo(file, current)
    async with budget(db, "upload"):
        return await _upload_photo(file, current)


async def _upload_photo(file, current):
    if (file.content_type or "") not in ("image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"):
        raise HTTPException(status_code=415, detail="Please upload a JPG, PNG, or WEBP photo")
    data = await file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="Each photo must be 5 MB or smaller")
    active = await db.photos.count_documents({"user_id": str(current["_id"]), "is_deleted": False, "storybook_id": None})
    if active >= MAX_PHOTOS:
        raise HTTPException(status_code=409, detail=f"You can attach up to {MAX_PHOTOS} photos per storybook")
    try:
        small = await run_blocking(_shrink_photo, data)
    except Exception:
        raise HTTPException(status_code=415, detail="That file doesn't look like a valid photo")
    path = f"{APP_NAME}/uploads/{current['_id']}/{uuid.uuid4()}.jpg"
    try:
        result = await run_blocking(put_object, path, small, "image/jpeg")
    except Exception:  # noqa: BLE001
        logger.warning("photo storage upload unavailable")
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
    async with budget(db, "upload"):
        data, ctype = await run_blocking(get_object, doc["storage_path"])
        return await _private_image_response(data, ctype or "image/jpeg")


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
            data, _ = await run_blocking(get_object, doc["storage_path"])
            if data and len(data) <= MAX_PHOTO_BYTES:
                refs.append(base64.b64encode(data).decode())
        except Exception:  # noqa: BLE001
            logger.warning("reference photo storage unavailable")
    return refs


async def _load_cover_images(body: CreateStoryInput, user_id: str, refs: list[str]) -> dict:
    front_id, back_id = _cover_photo_ids(body.model_dump())
    refs_by_id = dict(zip(body.photo_ids, refs)) if len(body.photo_ids) == len(refs) else {}

    async def photo_image(photo_id: str) -> str:
        if not photo_id:
            return ""
        photo_ref = refs_by_id.get(photo_id)
        if not photo_ref:
            loaded = await _load_refs([photo_id], user_id)
            photo_ref = loaded[0] if loaded else ""
        return f"data:image/jpeg;base64,{photo_ref}" if photo_ref else ""

    front = await photo_image(front_id)
    back = front if front_id == back_id else await photo_image(back_id)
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
        if paid else "Please retry creating this storybook."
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
        "_id": book_id, "completion_token": token, "status": "generating",
        "$or": [{"is_paid": True}, {"generation_state": "active"}],
        "completion_lease_until": {"$gt": utcnow_iso()},
    }


async def _save_generation(book_id: ObjectId, data: dict, token: str | None = None):
    if token:
        for field in ("cover_image", "back_cover_image"):
            if field in data:
                data[field] = await persist_image(book_id, data[field], field)
        for page in data.get("pages", []):
            page["image_base64"] = await persist_image(book_id, page.get("image_base64", ""), str(page.get("page_number", 0)))
    query = _completion_write_query(book_id, token) if token else {"_id": book_id}
    update = {"$set": data}
    if token:
        update["$unset"] = {"completion_token": "", "completion_lease_until": "", "generation_admission": "", "generation_state": ""}
    try:
        result = await db.storybooks.update_one(query, update)
    except PyMongoError as exc:
        if token:
            raise _CompletionStopped from exc
        raise
    if token and not result.matched_count:
        raise _CompletionStopped


async def _checkpoint_paid_page(book_id: ObjectId, token: str, number: int, page: dict, flags: list[dict]):
    image = page.get("image_base64") or ""
    valid = bool(image) and not any(not flag.get("resolved", True) for flag in flags)
    stored_image = await persist_image(book_id, image or FALLBACK_IMAGE_DATA_URL, str(number))
    page["image_base64"] = stored_image if image else ""
    data = {
        f"pages.{number - 1}.image_base64": stored_image,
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
    resume_book: dict | None = None,
):
    if paid_book and not completion_token:
        return
    try:
        refs = await _load_refs(body.photo_ids, user_id) if body.photo_ids else []
        if paid_book:
            async def checkpoint(number, page, flags):
                await _checkpoint_paid_page(book_id, completion_token, number, page, flags)

            generated = await complete_storybook(paid_book, body, refs, on_page_ready=checkpoint)
        else:
            if completion_token:
                async def story_checkpoint(data):
                    result = await db.storybooks.update_one(_completion_write_query(book_id, completion_token), {"$set": data})
                    if not result.matched_count:
                        raise _CompletionStopped

                async def page_checkpoint(number, page, flags):
                    page["image_base64"] = await persist_image(book_id, page.get("image_base64", ""), str(number))
                    update = {"$set": {f"pages.{number - 1}": page}}
                    if flags:
                        update["$push"] = {"review_flags": {"$each": flags}}
                    result = await db.storybooks.update_one(_completion_write_query(book_id, completion_token), update)
                    if not result.matched_count:
                        raise _CompletionStopped

                generated = await generate_storybook(
                    body, refs, preview_only=True, on_story_ready=story_checkpoint, on_page_ready=page_checkpoint,
                    resume_book=resume_book if resume_book and resume_book.get("text_checkpoint") else None,
                )
            else:
                generated = await generate_storybook(body, refs, preview_only=True)
        generated.update(await _load_cover_images(body, user_id, refs))
        if completion_token:
            for field in ("cover_image", "back_cover_image"):
                generated[field] = await persist_image(book_id, generated.get(field, ""), field)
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
                        "Illustration review is still pending for one or more images. Please retry creating this storybook."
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
        logger.warning("story generation failed (%s)", type(exc).__name__)
        msg = (
            "We could not complete your paid storybook. Please contact support; no new purchase is needed."
            if paid_book else "Our story engine is temporarily unavailable. Please try again a little later."
        )
        await _save_generation(book_id, {"status": "failed", "error": msg}, completion_token)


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


async def _run_paid_generation(book_id: ObjectId, token: str, active_lease=None, admission_lease=None):
    book_heartbeat = asyncio.create_task(_completion_heartbeat(book_id, token, asyncio.current_task()))
    resource_heartbeat = asyncio.create_task(heartbeat(db, [active_lease, admission_lease], asyncio.current_task()))
    try:
        book = await db.storybooks.find_one(_completion_write_query(book_id, token))
        if not book:
            return
        body = CreateStoryInput.model_validate(book["generation_input"])
        await _run_generation(book_id, body, book["user_id"], paid_book=book, completion_token=token)
    except _CompletionStopped:
        return
    except Exception:
        logger.warning("paid completion could not start")
        try:
            await _save_generation(book_id, {"status": "failed", "error": "Could not complete your paid storybook. Please contact support."}, token)
        except _CompletionStopped:
            pass
    finally:
        book_heartbeat.cancel()
        resource_heartbeat.cancel()
        await asyncio.gather(book_heartbeat, resource_heartbeat, return_exceptions=True)
        await release(db, active_lease)
        await release(db, admission_lease)


def _recoverable_completion_query() -> dict:
    return {
        "is_paid": True, "is_preview": True, "status": {"$in": ["ready", "generating"]},
        "$or": [
            {"completion_lease_until": None},
            {"completion_lease_until": {"$lte": utcnow_iso()}},
        ],
    }


async def schedule_paid_completion(book_id: ObjectId):
    admission_lease = await acquire(db, "admission")
    if not admission_lease:
        return None
    try:
        active_lease = await acquire(db, "generation")
    except BaseException:
        await release(db, admission_lease)
        raise
    if not active_lease:
        await release(db, admission_lease)
        return None
    token = uuid.uuid4().hex
    try:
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
    except BaseException:
        await release(db, active_lease)
        await release(db, admission_lease)
        raise
    if claimed:
        task = asyncio.create_task(_run_paid_generation(book_id, token, active_lease, admission_lease))
        _bg_tasks.add(task)
        task.add_done_callback(_bg_tasks.discard)
    else:
        await release(db, active_lease)
        await release(db, admission_lease)
    return claimed


async def recover_paid_completions():
    async for book in db.storybooks.find(_recoverable_completion_query(), {"_id": 1}).limit(20):
        await schedule_paid_completion(book["_id"])


async def _run_new_generation(book, token, active, admission):
    worker = asyncio.current_task()
    lease_task = asyncio.create_task(heartbeat(db, [active, admission], worker))
    book_task = asyncio.create_task(_completion_heartbeat(book["_id"], token, worker))
    try:
        await _run_generation(book["_id"], CreateStoryInput.model_validate(book["generation_input"]),
                              book["user_id"], completion_token=token, resume_book=book)
    finally:
        lease_task.cancel()
        book_task.cancel()
        await asyncio.gather(lease_task, book_task, return_exceptions=True)
        await release(db, active)
        await release(db, admission)


async def recover_new_generations(book_id=None):
    query = {"status": "generating", "generation_state": {"$in": ["queued", "active"]},
             "$or": [{"completion_lease_until": None}, {"completion_lease_until": {"$lte": utcnow_iso()}}]}
    if book_id:
        query["_id"] = book_id
    leases = [
        {"_id": slot["_id"], "token": slot["token"]}
        async for slot in db.resource_slots.find(
            {"_id": {"$in": [f"admission:{index}" for index in range(LIMITS["admission"])]},
             "until": {"$gt": utcnow_iso()}},
            {"token": 1},
        ).limit(LIMITS["admission"])
    ]
    # Renew every admitted waiting job first. Expired/orphaned jobs cannot starve
    # queue heartbeats, even after repeated restarts leave many recoverable rows.
    await _schedule_new_candidates({**query, "generation_admission": {"$in": leases}}, LIMITS["admission"])
    await _schedule_new_candidates({**query, "generation_admission": {"$nin": leases}}, 20)


async def _schedule_new_candidates(query, limit):
    # Never materialize image-bearing documents while scanning a backlog.
    async for item in db.storybooks.find(query, {"_id": 1, "generation_admission": 1}).limit(limit):
        admission = item.get("generation_admission")
        if not admission or not await renew(db, admission):
            admission = await acquire(db, "admission")
            if not admission:
                continue
            updated = await db.storybooks.update_one({"_id": item["_id"], **query}, {"$set": {"generation_admission": admission}})
            if not updated.matched_count:
                await release(db, admission)
                continue
        active = await acquire(db, "generation")
        if not active:
            continue
        token = uuid.uuid4().hex
        try:
            book = await db.storybooks.find_one_and_update(
                {"_id": item["_id"], **query},
                {"$set": {"completion_token": token, "completion_lease_until": (
                    datetime.now(timezone.utc) + timedelta(seconds=COMPLETION_LEASE_SECONDS)
                ).isoformat(), "generation_state": "active"}},
                return_document=ReturnDocument.AFTER,
            )
            if book:
                task = asyncio.create_task(_run_new_generation(book, token, active, admission))
                _bg_tasks.add(task)
                task.add_done_callback(_bg_tasks.discard)
            else:
                await release(db, active)
        except BaseException:
            await release(db, active)
            raise


async def _completion_recovery_loop():
    while True:
        await asyncio.sleep(COMPLETION_HEARTBEAT_SECONDS)
        try:
            await recover_paid_completions()
            await recover_new_generations()
            from resource import getrusage, RUSAGE_SELF
            queued = await db.storybooks.count_documents({"status": "generating", "generation_state": "queued"})
            active = await db.storybooks.count_documents({"status": "generating", "completion_lease_until": {"$gt": utcnow_iso()}})
            logger.info("resource usage peak_rss_kib=%d local_tasks=%d queued=%d active=%d active_limit=%d admission_limit=%d",
                        getrusage(RUSAGE_SELF).ru_maxrss, len(_bg_tasks), queued, active, LIMITS["generation"], LIMITS["admission"])
        except Exception:
            logger.warning("generation recovery unavailable; will retry")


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
    admission = await acquire(db, "admission")
    if not admission:
        raise HTTPException(429, "Story generation is busy. Please retry shortly.", headers={"Retry-After": "20"})
    try:
        await _claim_preview_quota(current["_id"])
    except BaseException:
        await release(db, admission)
        raise
    generation_input = body.model_copy(update={
        "photo_ids": limited_photo_ids,
        "photo_metadata": normalized_photo_metadata,
        "custom_prayer_request": "",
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
        status="generating",
        is_preview=False,
        generation_input=generation_input.model_dump(),
    )
    document = book.to_mongo()
    document.update({"generation_state": "queued", "generation_admission": admission})
    try:
        result = await db.storybooks.insert_one(document)
    except BaseException:
        await release(db, admission)
        raise
    book.id = str(result.inserted_id)
    if limited_photo_ids:
        ids = [ObjectId(p) for p in limited_photo_ids if ObjectId.is_valid(p)]
        await db.photos.update_many({"_id": {"$in": ids}, "user_id": str(current["_id"])}, {"$set": {"storybook_id": book.id}})
    # The Storybook is a single fixed product; the paid custom prayer add-on is no longer offered.
    # Start immediately when capacity exists; the durable queue survives scheduling failures.
    try:
        await recover_new_generations(result.inserted_id)
    except Exception:
        logger.warning("new generation remains queued for recovery")
    return book.model_dump(by_alias=False)


@api_router.get("/storybooks")
async def list_storybooks(current=Depends(get_current_user), limit: Annotated[int, Query(ge=1, le=100)] = 50, offset: Annotated[int, Query(ge=0)] = 0):
    cursor = db.storybooks.find(
        {"user_id": str(current["_id"])},
        {"pages": 0, "cover_image": 0, "back_cover_image": 0, "generation_input": 0,
         "generation_admission": 0, "completion_token": 0},
    ).sort([("created_at", -1), ("_id", -1)]).skip(offset).limit(limit)
    items = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        items.append(doc)
    return items


async def _owned_book(book_id: str, current, with_images: bool = True) -> dict:
    try:
        query = {"_id": ObjectId(book_id)}
        if with_images:
            doc = await db.storybooks.find_one(query)
        else:
            doc = await db.storybooks.find_one(
                query, {"pages.image_base64": 0, "cover_image": 0, "back_cover_image": 0},
            )
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid storybook id")
    if not doc or doc.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Storybook not found")
    return doc


@api_router.put("/storybooks/{book_id}/preview-edit")
async def edit_preview(book_id: str, body: PreviewEditInput, current=Depends(get_current_user)):
    async with budget(db, "upload"):
        return await _edit_preview(book_id, body, current)


async def _edit_preview(book_id, body, current):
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
    return asset_urls(book, f"/api/storybooks/{book_id}")


@api_router.get("/storybooks/{book_id}")
async def get_storybook(book_id: str, current=Depends(get_current_user)):
    async with budget(db, "upload"):
        return await _get_storybook(book_id, current)


async def _get_storybook(book_id, current):
    doc = await _owned_book(book_id, current)
    if doc.get("is_paid") and doc.get("is_preview") and doc.get("status") in ("ready", "generating"):
        claimed = await schedule_paid_completion(doc["_id"])
        if claimed:
            doc = claimed
    doc = await _coerce_ready_without_images(doc)
    book = Storybook.from_mongo(doc)
    return asset_urls(book.model_dump(by_alias=False), f"/api/storybooks/{book_id}")


@api_router.get("/storybooks/{book_id}/status")
async def storybook_status(book_id: str, current=Depends(get_current_user)):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(400, "Invalid storybook id")
    doc = await db.storybooks.find_one(
        {"_id": ObjectId(book_id), "user_id": str(current["_id"])},
        {"status": 1, "is_paid": 1, "is_preview": 1, "error": 1, "page_count": 1, "recipient_name": 1},
    )
    if not doc:
        raise HTTPException(404, "Storybook not found")
    return {"id": book_id, "status": doc.get("status", "generating"), "is_paid": bool(doc.get("is_paid")),
            "is_preview": bool(doc.get("is_preview")), "error": doc.get("error", ""),
            "page_count": doc.get("page_count", STORYBOOK_PAGE_COUNT), "recipient_name": doc.get("recipient_name", "")}


async def _asset_response(book_id, slot, query):
    async with budget(db, "upload"):
        return await _loaded_asset_response(book_id, slot, query)


async def _loaded_asset_response(book_id, slot, query):
    if slot in ("cover", "back-cover"):
        field = "cover_image" if slot == "cover" else "back_cover_image"
        projection = {field: 1}
    else:
        try:
            number = int(slot)
        except ValueError:
            raise HTTPException(404, "Image not found")
        if not 1 <= number <= 20:
            raise HTTPException(404, "Image not found")
        projection = {"status": 1, "pages": {"$slice": [number - 1, 1]}}
    doc = await db.storybooks.find_one(query, projection)
    if not doc:
        raise HTTPException(404, "Image not found")
    value = doc.get(field, "") if slot in ("cover", "back-cover") else (doc.get("pages") or [{}])[0].get("image_base64", "")
    data = await run_blocking(decode_image, value)
    if not data:
        raise HTTPException(404, "Image not found")
    return await _private_image_response(data, "image/jpeg")


async def _private_image_response(data, content_type):
    directory = output_directory()
    path = directory / "image"
    try:
        await run_blocking(path.write_bytes, data)
    except BaseException:
        remove_output(directory)
        raise
    return _DownloadResponse(
        path, media_type=content_type,
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
        background=BackgroundTask(remove_output, directory),
    )


@api_router.get("/storybooks/{book_id}/assets/{slot}")
async def storybook_asset(book_id: str, slot: str, current=Depends(get_current_user)):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(404, "Image not found")
    return await _asset_response(book_id, slot, {"_id": ObjectId(book_id), "user_id": str(current["_id"])})


@api_router.get("/shared/{token}/assets/{slot}")
async def shared_asset(token: str, slot: str):
    return await _asset_response(None, slot, {"share_token": token, "share_enabled": True, "is_paid": True,
                                            "status": "ready", "is_preview": {"$ne": True}})


@api_router.get("/storybooks/{book_id}/download")
async def download_storybook(book_id: str, format: str = "pdf", current=Depends(get_current_user)):
    async with budget(db, "pdf"):
        return await _download_storybook(book_id, format, current)


async def _download_storybook(book_id, format, current):
    doc = await _owned_book(book_id, current)
    if doc.get("status", "ready") != "ready" or doc.get("is_preview"):
        raise HTTPException(status_code=409, detail="Storybook is not ready yet")
    if not doc.get("is_paid"):
        raise HTTPException(status_code=402, detail="Please complete payment for your printed storybook")
    slug = re.sub(r"[^a-z0-9]+", "-", doc.get("title", "storybook").lower()).strip("-") or "storybook"
    directory = output_directory()
    try:
        path = await run_blocking(build_download_files, doc, directory, format == "zip")
    except BaseException:
        remove_output(directory)
        raise
    ext = "zip" if format == "zip" else "pdf"
    return _DownloadResponse(path, media_type="application/zip" if ext == "zip" else "application/pdf",
                            filename=f"{slug}.{ext}", background=BackgroundTask(remove_output, directory))


class _DownloadResponse(FileResponse):
    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            remove_output(Path(self.path).parent)


# ---------- Gift sharing ----------
def _public_book(doc: dict, owner: dict | None) -> dict:
    book = Storybook.from_mongo(doc).model_dump(by_alias=False)
    for k in ("user_id", "photo_ids", "photo_notes", "photo_metadata", "photos_deleted_at", "custom_prayer_request", "generation_input", "completion_started", "completion_token", "completion_lease_until", "metadata_revision", "approved_for_print", "approved_at", "approved_by", "print_order_placed", "print_order_id", "paid_at", "share_token", "share_enabled", "order_id", "error", "review_flags", "needs_review", "cover_prompt", "front_cover_photo_id", "back_cover_photo_id"):
        book.pop(k, None)
    book["sender_name"] = (owner or {}).get("name", "").split(" ")[0] if owner else ""
    return asset_urls(book, f"/api/shared/{doc.get('share_token', '')}")


@api_router.post("/storybooks/{book_id}/share")
async def share_storybook(book_id: str, body: ShareInput, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current, with_images=False)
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
    doc = await _owned_book(book_id, current, with_images=False)
    await db.storybooks.update_one({"_id": doc["_id"]}, {"$set": {"share_enabled": False}})
    return {"ok": True, "share_enabled": False}


@api_router.get("/shared/{token}")
async def get_shared(token: str):
    async with budget(db, "upload"):
        return await _get_shared(token)


async def _get_shared(token):
    doc = await db.storybooks.find_one({"share_token": token, "share_enabled": True, "is_paid": True,
                                      "status": "ready", "is_preview": {"$ne": True}})
    if not doc:
        raise HTTPException(status_code=404, detail="This gift link is no longer available")
    owner = await db.users.find_one({"_id": ObjectId(doc["user_id"])}) if ObjectId.is_valid(doc.get("user_id", "")) else None
    return _public_book(doc, owner)


@api_router.delete("/storybooks/{book_id}")
async def delete_storybook(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current, with_images=False)
    await _delete_book_photos(doc)
    await db.storybooks.delete_one({"_id": doc["_id"]})
    return {"ok": True}


app.include_router(auth_router)
app.include_router(payments_router)
app.include_router(print_orders_router)
app.include_router(admin_router)
app.include_router(api_router)

app.add_middleware(BodyLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=_cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    try:
        await _ping_database()
        await _initialize_database()
        app.state.database_available = True
        import story_service
        story_service._review_database = db
        _start_completion_recovery()
    except PyMongoError as exc:
        app.state.database_available = False
        logger.warning("MongoDB unavailable during startup; starting in degraded mode: %s", exc)


@app.on_event("shutdown")
async def on_shutdown():
    tasks = list(_bg_tasks)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await close_openai_client()
    client.close()
