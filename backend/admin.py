from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

import base64
import math

from auth import get_current_user
from database import db
from models import utcnow_iso
from pricing import current_storybook_price, public_pricing_at
from storage import get_object
from story_service import regenerate_page_image

FLAG_QUERY = {"$or": [{"status": {"$in": ["refused", "failed"]}}, {"needs_review": True}]}

admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


def _is_admin_user(user: dict) -> bool:
    role = str(user.get("role", "")).lower()
    if role == "admin":
        return True
    return bool(user.get("is_admin") or user.get("isAdmin") or user.get("admin"))


async def require_admin(current=Depends(get_current_user)):
    if not _is_admin_user(current):
        raise HTTPException(status_code=403, detail="Admin access required")
    return current


def _ser(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


async def _user_map(user_ids: set[str]) -> dict:
    ids = [ObjectId(u) for u in user_ids if ObjectId.is_valid(u)]
    out = {}
    async for u in db.users.find({"_id": {"$in": ids}}, {"name": 1, "email": 1}):
        out[str(u["_id"])] = {"name": u.get("name", ""), "email": u.get("email", "")}
    return out


@admin_router.get("/stats")
async def stats(_=Depends(require_admin)):
    paid = db.orders.aggregate([{"$match": {"status": "paid"}}, {"$group": {"_id": None, "total": {"$sum": "$amount"}, "count": {"$sum": 1}}}])
    rev = await paid.to_list(1)
    return {
        "users": await db.users.count_documents({}),
        "storybooks": await db.storybooks.count_documents({}),
        "paid_orders": rev[0]["count"] if rev else 0,
        "revenue": round(rev[0]["total"], 2) if rev else 0,
        "unread_messages": await db.contact_messages.count_documents({"read": False}),
        "flagged": await db.storybooks.count_documents({**FLAG_QUERY, "reviewed": {"$ne": True}}),
    }


@admin_router.get("/messages")
async def messages(_=Depends(require_admin)):
    items = [_ser(d) async for d in db.contact_messages.find({}, {"ip": 0}).sort("created_at", -1).limit(200)]
    return items


@admin_router.patch("/messages/{msg_id}")
async def mark_message(msg_id: str, body: dict, _=Depends(require_admin)):
    if not ObjectId.is_valid(msg_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    update = {}
    if "read" in body:
        update["read"] = bool(body["read"])
    if "resolved" in body:
        update["resolved"] = bool(body["resolved"])
        update["resolved_at"] = utcnow_iso() if body["resolved"] else None
    if update:
        await db.contact_messages.update_one({"_id": ObjectId(msg_id)}, {"$set": update})
    return {"ok": True}


@admin_router.get("/pricing")
async def admin_pricing(_=Depends(require_admin)):
    return public_pricing_at(await current_storybook_price())


@admin_router.put("/pricing")
async def update_pricing(body: dict, _=Depends(require_admin)):
    if isinstance(body.get("storybook_price"), bool):
        raise HTTPException(status_code=422, detail="storybook_price must be a valid amount")
    try:
        price = float(body["storybook_price"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=422, detail="storybook_price must be a valid amount")
    if not math.isfinite(price) or price < 0.01 or price > 9999.99:
        raise HTTPException(status_code=422, detail="storybook_price must be between 0.01 and 9999.99")
    price = round(price, 2)
    await db.app_settings.update_one(
        {"_id": "pricing"},
        {"$set": {"storybook_price": price, "updated_at": utcnow_iso()}},
        upsert=True,
    )
    return public_pricing_at(price)


@admin_router.get("/orders")
async def orders(_=Depends(require_admin)):
    items = [_ser(d) async for d in db.orders.find({}).sort("created_at", -1).limit(300)]
    users = await _user_map({o["user_id"] for o in items})
    for o in items:
        o["customer"] = users.get(o["user_id"], {})
    return items


@admin_router.get("/flagged")
async def flagged(_=Depends(require_admin)):
    cursor = db.storybooks.find(FLAG_QUERY, {"pages.image_base64": 0}).sort("created_at", -1).limit(200)
    items = []
    async for d in cursor:
        flagged_idx = [f["page"] for f in d.get("review_flags", []) if not f.get("resolved")]
        thumbs = {}
        if flagged_idx:
            full = await db.storybooks.find_one({"_id": d["_id"]}, {"cover_image": 1, "pages.image_base64": 1})
            for i in flagged_idx:
                thumbs[str(i)] = full.get("cover_image", "") if i == 0 else (full["pages"][i - 1].get("image_base64", "") if i - 1 < len(full.get("pages", [])) else "")
        d["flagged_images"] = thumbs
        d.pop("cover_image", None)
        items.append(_ser(d))
    users = await _user_map({b["user_id"] for b in items})
    for b in items:
        b["customer"] = users.get(b["user_id"], {})
    return items


@admin_router.post("/flagged/{book_id}/regenerate/{page_index}")
async def regenerate_flagged_page(book_id: str, page_index: int, _=Depends(require_admin)):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    book = await db.storybooks.find_one({"_id": ObjectId(book_id)})
    if not book or book.get("status") != "ready":
        raise HTTPException(status_code=404, detail="Storybook not found or not ready")
    if page_index < 0 or page_index > len(book.get("pages", [])):
        raise HTTPException(status_code=400, detail="Invalid page index")
    refs = []
    if book.get("photo_ids") and not book.get("photos_deleted_at"):
        async for ph in db.photos.find({"_id": {"$in": [ObjectId(p) for p in book["photo_ids"] if ObjectId.is_valid(p)]}, "is_deleted": False}):
            try:
                data, _ = get_object(ph["storage_path"])
                if data:
                    refs.append(base64.b64encode(data).decode())
            except Exception:  # noqa: BLE001
                pass
    img, rev = await regenerate_page_image(book, page_index, refs)
    if not img:
        raise HTTPException(status_code=502, detail="Illustration could not be regenerated. Please try again.")
    flags = [f for f in book.get("review_flags", []) if f.get("page") != page_index]
    if not rev.get("ok", True):
        flags.append({"page": page_index, "issues": rev.get("issues", []), "regenerated": True, "resolved": False})
    update = {"review_flags": flags, "needs_review": any(not f.get("resolved", True) for f in flags), "reviewed": False}
    if page_index == 0:
        update["cover_image"] = img
    else:
        update[f"pages.{page_index - 1}.image_base64"] = img
    await db.storybooks.update_one({"_id": book["_id"]}, {"$set": update})
    return {"ok": True, "page": page_index, "review": rev, "image": img, "needs_review": update["needs_review"]}


@admin_router.patch("/flagged/{book_id}")
async def review_flagged(book_id: str, body: dict, _=Depends(require_admin)):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    await db.storybooks.update_one(
        {"_id": ObjectId(book_id)},
        {"$set": {"reviewed": bool(body.get("reviewed", True)), "review_note": str(body.get("note", ""))[:500], "reviewed_at": utcnow_iso()}},
    )
    return {"ok": True}
