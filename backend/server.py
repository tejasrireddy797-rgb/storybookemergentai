import asyncio
import logging
import os
import re

from bson import ObjectId
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response
from starlette.middleware.cors import CORSMiddleware

load_dotenv()

from auth import auth_router, get_current_user, seed_admin  # noqa: E402
from database import client, db  # noqa: E402
from models import ContactInput, CreateStoryInput, Storybook, utcnow_iso  # noqa: E402
from payments import payments_router  # noqa: E402
from pdf_service import build_pdf, build_zip  # noqa: E402
from pricing import PAGE_COUNTS, public_pricing, tier_for_pages  # noqa: E402
from story_service import RefusalError, generate_storybook  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Faith Storybook API")
api_router = APIRouter(prefix="/api")
_bg_tasks = set()


@api_router.get("/")
async def root():
    return {"message": "Faith Storybook API"}


@api_router.get("/pricing")
async def pricing():
    return public_pricing()


@api_router.post("/contact", status_code=201)
async def contact(body: ContactInput):
    doc = {**body.model_dump(), "read": False, "created_at": utcnow_iso()}
    res = await db.contact_messages.insert_one(doc)
    return {"id": str(res.inserted_id), "ok": True}


async def _run_generation(book_id: ObjectId, body: CreateStoryInput):
    try:
        generated = await generate_storybook(body)
        await db.storybooks.update_one({"_id": book_id}, {"$set": {**generated, "status": "ready", "error": ""}})
    except RefusalError as exc:
        await db.storybooks.update_one({"_id": book_id}, {"$set": {"status": "refused", "error": exc.message}})
    except Exception as exc:  # noqa: BLE001
        logger.exception("story generation failed")
        msg = "Our story engine is temporarily unavailable. Please try again a little later." if "Budget" in str(exc) or "RateLimit" in str(exc) else f"Could not generate the story: {str(exc)[:150]}"
        await db.storybooks.update_one({"_id": book_id}, {"$set": {"status": "failed", "error": msg}})


@api_router.post("/storybooks", status_code=202)
async def create_storybook(body: CreateStoryInput, current=Depends(get_current_user)):
    if body.page_count not in PAGE_COUNTS:
        raise HTTPException(status_code=422, detail=f"Page count must be one of {PAGE_COUNTS}")
    tier = tier_for_pages(body.page_count)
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
        custom_prayer_request=body.custom_prayer_request,
        status="generating",
    )
    result = await db.storybooks.insert_one(book.to_mongo())
    book.id = str(result.inserted_id)
    task = asyncio.create_task(_run_generation(result.inserted_id, body))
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


@api_router.get("/storybooks/{book_id}")
async def get_storybook(book_id: str, current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    book = Storybook.from_mongo(doc)
    return book.model_dump(by_alias=False)


@api_router.get("/storybooks/{book_id}/download")
async def download_storybook(book_id: str, format: str = "pdf", current=Depends(get_current_user)):
    doc = await _owned_book(book_id, current)
    if doc.get("status", "ready") != "ready":
        raise HTTPException(status_code=409, detail="Storybook is not ready yet")
    if not doc.get("is_paid"):
        raise HTTPException(status_code=402, detail="Please complete your purchase to download this storybook")
    pdf = await asyncio.to_thread(build_pdf, doc)
    slug = re.sub(r"[^a-z0-9]+", "-", doc.get("title", "storybook").lower()).strip("-") or "storybook"
    if format == "zip":
        data = await asyncio.to_thread(build_zip, doc, pdf)
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{slug}.zip"'})
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'})


@api_router.delete("/storybooks/{book_id}")
async def delete_storybook(book_id: str, current=Depends(get_current_user)):
    try:
        res = await db.storybooks.delete_one(
            {"_id": ObjectId(book_id), "user_id": str(current["_id"])}
        )
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid storybook id")
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Storybook not found")
    return {"ok": True}


app.include_router(auth_router)
app.include_router(payments_router)
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=[os.environ.get("FRONTEND_URL", "http://localhost:3000"), "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    await db.users.create_index("email", unique=True)
    await seed_admin()


@app.on_event("shutdown")
async def on_shutdown():
    client.close()
