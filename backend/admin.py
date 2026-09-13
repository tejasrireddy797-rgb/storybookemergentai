from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from auth import get_current_user
from database import db
from models import utcnow_iso

admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


async def require_admin(current=Depends(get_current_user)):
    if current.get("role") != "admin":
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
        "flagged": await db.storybooks.count_documents({"status": {"$in": ["refused", "failed"]}, "reviewed": {"$ne": True}}),
    }


@admin_router.get("/messages")
async def messages(_=Depends(require_admin)):
    items = [_ser(d) async for d in db.contact_messages.find({}, {"ip": 0}).sort("created_at", -1).limit(200)]
    return items


@admin_router.patch("/messages/{msg_id}")
async def mark_message(msg_id: str, body: dict, _=Depends(require_admin)):
    if not ObjectId.is_valid(msg_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    await db.contact_messages.update_one({"_id": ObjectId(msg_id)}, {"$set": {"read": bool(body.get("read", True))}})
    return {"ok": True}


@admin_router.get("/orders")
async def orders(_=Depends(require_admin)):
    items = [_ser(d) async for d in db.orders.find({}).sort("created_at", -1).limit(300)]
    users = await _user_map({o["user_id"] for o in items})
    for o in items:
        o["customer"] = users.get(o["user_id"], {})
    return items


@admin_router.get("/flagged")
async def flagged(_=Depends(require_admin)):
    cursor = db.storybooks.find(
        {"status": {"$in": ["refused", "failed"]}},
        {"pages": 0, "cover_image": 0},
    ).sort("created_at", -1).limit(200)
    items = [_ser(d) async for d in cursor]
    users = await _user_map({b["user_id"] for b in items})
    for b in items:
        b["customer"] = users.get(b["user_id"], {})
    return items


@admin_router.patch("/flagged/{book_id}")
async def review_flagged(book_id: str, body: dict, _=Depends(require_admin)):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    await db.storybooks.update_one(
        {"_id": ObjectId(book_id)},
        {"$set": {"reviewed": bool(body.get("reviewed", True)), "review_note": str(body.get("note", ""))[:500], "reviewed_at": utcnow_iso()}},
    )
    return {"ok": True}
