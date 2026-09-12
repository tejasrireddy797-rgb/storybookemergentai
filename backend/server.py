import logging
import os

from bson import ObjectId
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from starlette.middleware.cors import CORSMiddleware

load_dotenv()

from auth import auth_router, get_current_user, seed_admin  # noqa: E402
from database import client, db  # noqa: E402
from models import CreateStoryInput, Storybook  # noqa: E402
from story_service import RefusalError, generate_storybook  # noqa: E402

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Faith Storybook API")
api_router = APIRouter(prefix="/api")


@api_router.get("/")
async def root():
    return {"message": "Faith Storybook API"}


@api_router.post("/storybooks")
async def create_storybook(body: CreateStoryInput, current=Depends(get_current_user)):
    try:
        generated = await generate_storybook(body)
    except RefusalError as exc:
        raise HTTPException(status_code=422, detail=exc.message)
    except Exception as exc:  # noqa: BLE001
        logger.exception("story generation failed")
        raise HTTPException(status_code=500, detail=f"Could not generate the story: {str(exc)[:150]}")

    book = Storybook(
        user_id=str(current["_id"]),
        title=generated["title"],
        subtitle=generated["subtitle"],
        dedication=generated["dedication"],
        recipient_name=body.recipient_name,
        occasion=body.occasion,
        tradition=body.tradition,
        values=body.values,
        tone=body.tone,
        art_style=body.art_style,
        bible_verse=body.bible_verse,
        bible_reference=body.bible_reference,
        cover_image=generated["cover_image"],
        pages=generated["pages"],
        closing_blessing=generated["closing_blessing"],
    )
    doc = book.to_mongo()
    result = await db.storybooks.insert_one(doc)
    book.id = str(result.inserted_id)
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


@api_router.get("/storybooks/{book_id}")
async def get_storybook(book_id: str, current=Depends(get_current_user)):
    try:
        doc = await db.storybooks.find_one({"_id": ObjectId(book_id)})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid storybook id")
    if not doc or doc.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Storybook not found")
    book = Storybook.from_mongo(doc)
    return book.model_dump(by_alias=False)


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
