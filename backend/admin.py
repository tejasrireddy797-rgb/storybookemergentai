from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response

import base64
import math
import asyncio
import io
from typing import Annotated

from auth import get_current_user
from database import db
from models import utcnow_iso
from pricing import MAX_PRINT_AMOUNT, configured_pricing, validate_print_amount
from storage import get_object
from story_service import regenerate_page_image
from image_assets import checked_image, decode_image, persist_image
from resource_limits import budget, run_blocking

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
async def messages(_=Depends(require_admin), limit: Annotated[int, Query(ge=1, le=100)] = 100, offset: Annotated[int, Query(ge=0)] = 0):
    items = [_ser(d) async for d in db.contact_messages.find({}, {"ip": 0}).sort("created_at", -1).skip(offset).limit(limit)]
    return items


@admin_router.patch("/messages/{msg_id}")
async def mark_message(msg_id: str, body: dict, _=Depends(require_admin)):
    if not ObjectId.is_valid(msg_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    if not body or set(body) - {"read", "resolved"} or any(type(v) is not bool for v in body.values()):
        raise HTTPException(status_code=422, detail="Provide read or resolved as boolean values")
    update = {**body, "updated_at": utcnow_iso()}
    if "read" in body:
        update["read_at"] = update["updated_at"] if body["read"] else None
    if "resolved" in body:
        update["resolved_at"] = update["updated_at"] if body["resolved"] else None
    result = await db.contact_messages.update_one({"_id": ObjectId(msg_id)}, {"$set": update})
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Message not found")
    return {"ok": True}


@admin_router.post("/messages/{msg_id}/replies")
async def reply_message(msg_id: str, body: dict, current=Depends(require_admin)):
    if not ObjectId.is_valid(msg_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    text = body.get("text")
    subject = body.get("subject")
    if set(body) - {"text", "subject"} or not isinstance(text, str) or not 1 <= len(text.strip()) <= 10000:
        raise HTTPException(status_code=422, detail="Reply text must contain 1 to 10000 characters")
    if subject is not None and (not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 200 or "\r" in subject or "\n" in subject):
        raise HTTPException(status_code=422, detail="Subject must contain 1 to 200 characters without line breaks")
    message = await db.contact_messages.find_one({"_id": ObjectId(msg_id)})
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    subject = subject.strip() if subject is not None else f"Re: {message.get('subject') or 'Your support request'}"
    subject = subject.replace("\r", " ").replace("\n", " ")[:200]
    from email_service import send_email
    try:
        sent = await send_email(message["email"], subject, text.strip())
    except Exception:
        sent = False
    if not sent:
        raise HTTPException(status_code=502, detail="Reply could not be sent. No reply was saved.")
    now = utcnow_iso()
    reply = {"text": text.strip(), "subject": subject, "sent_at": now, "admin_id": str(current["_id"]),
             "admin_name": current.get("name") or "Admin", "admin_email": current.get("email")}
    await db.contact_messages.update_one(
        {"_id": message["_id"]},
        {"$push": {"replies": reply}, "$set": {
            "read": True, "resolved": True, "replied_at": now, "updated_at": now,
            "resolved_at": now, "resolved_by": str(current["_id"]),
        }},
    )
    return {"ok": True, "reply": reply}


@admin_router.get("/pricing")
async def get_pricing(_=Depends(require_admin)):
    return await configured_pricing(db)


@admin_router.put("/pricing")
async def update_pricing(body: dict, current=Depends(require_admin)):
    if set(body) not in ({"print_amount"}, {"storybook_price"}):
        raise HTTPException(status_code=422, detail="Provide only print_amount or storybook_price")
    try:
        if "storybook_price" in body:
            price = body["storybook_price"]
            if isinstance(price, bool):
                raise ValueError("storybook_price must be a valid amount")
            price = float(price)
            if not math.isfinite(price) or not 0.50 <= price <= MAX_PRINT_AMOUNT / 100:
                raise ValueError("storybook_price must be between 0.50 and 9999.99 dollars")
            amount = validate_print_amount(int(round(price * 100)))
        else:
            amount = validate_print_amount(body["print_amount"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await db.settings.update_one(
        {"_id": "pricing"},
        {"$set": {"print_amount": amount, "updated_at": utcnow_iso(), "updated_by": str(current.get("_id", ""))},
         "$unset": {"storybook_price": ""}},
        upsert=True,
    )
    return await configured_pricing(db)


@admin_router.get("/print-orders")
async def print_orders(_=Depends(require_admin), limit: Annotated[int, Query(ge=1, le=100)] = 100, offset: Annotated[int, Query(ge=0)] = 0):
    items = [_ser(d) async for d in db.print_orders.find(
        {}, {key: 1 for key in (
            "orderId", "order_id", "customerId", "customer_id", "storybookId", "storybook_id",
            "email", "provider", "status", "statusMessage", "status_message", "rpiOrderId", "rpi_order_id",
            "approved_for_print", "approved_at", "trackingInfo", "tracking_info",
            "createdAt", "created_at", "updatedAt", "updated_at",
        )},
    ).sort("createdAt", -1).skip(offset).limit(limit)]
    users = await _user_map({o.get("customerId", o.get("customer_id")) for o in items if o.get("customerId", o.get("customer_id"))})
    for order in items:
        order["customer"] = users.get(order.get("customerId", order.get("customer_id")), {})
    return items


@admin_router.get("/orders")
async def orders(_=Depends(require_admin), limit: Annotated[int, Query(ge=1, le=100)] = 100, offset: Annotated[int, Query(ge=0)] = 0):
    items = [_ser(d) async for d in db.orders.find({}).sort("created_at", -1).skip(offset).limit(limit)]
    users = await _user_map({o["user_id"] for o in items})
    for o in items:
        o["customer"] = users.get(o["user_id"], {})
    return items


@admin_router.get("/flagged")
async def flagged(_=Depends(require_admin), limit: Annotated[int, Query(ge=1, le=100)] = 100, offset: Annotated[int, Query(ge=0)] = 0):
    cursor = db.storybooks.find(FLAG_QUERY, {"pages.image_base64": 0, "cover_image": 0, "back_cover_image": 0,
                                          "generation_input": 0, "generation_admission": 0, "completion_token": 0}).sort("created_at", -1).skip(offset).limit(limit)
    items = []
    async for d in cursor:
        flagged_idx = [f["page"] for f in d.get("review_flags", []) if not f.get("resolved")]
        thumbs = {}
        for i in flagged_idx:
            thumbs[str(i)] = f"/api/admin/flagged/{d['_id']}/thumbnail/{i}"
        d["flagged_images"] = thumbs
        d.pop("cover_image", None)
        items.append(_ser(d))
    users = await _user_map({b["user_id"] for b in items})
    for b in items:
        b["customer"] = users.get(b["user_id"], {})
    return items


def _thumbnail(value):
    raw = decode_image(value)
    with checked_image(raw) as source:
        source.thumbnail((240, 240))
        with source.convert("RGB") as image:
            output = io.BytesIO()
            image.save(output, "JPEG", quality=65)
            return output.getvalue()


@admin_router.get("/flagged/{book_id}/thumbnail/{page_index}")
async def flagged_thumbnail(book_id: str, page_index: int, _=Depends(require_admin)):
    if not ObjectId.is_valid(book_id) or not 0 <= page_index <= 20:
        raise HTTPException(404, "Image not found")
    async with budget(db, "upload"):
        return await _flagged_thumbnail(book_id, page_index)


async def _flagged_thumbnail(book_id, page_index):
    projection = {"cover_image": 1} if page_index == 0 else {"status": 1, "pages": {"$slice": [page_index - 1, 1]}}
    doc = await db.storybooks.find_one({"_id": ObjectId(book_id)}, projection)
    if not doc:
        raise HTTPException(404, "Image not found")
    value = doc.get("cover_image", "") if page_index == 0 else (doc.get("pages") or [{}])[0].get("image_base64", "")
    try:
        data = await run_blocking(_thumbnail, value)
    except Exception:
        raise HTTPException(404, "Image not found")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})


@admin_router.post("/flagged/{book_id}/regenerate/{page_index}")
async def regenerate_flagged_page(book_id: str, page_index: int, _=Depends(require_admin)):
    async with budget(db, "admission"):
        async with budget(db, "generation"):
            return await _regenerate_flagged_page(book_id, page_index)


async def _regenerate_flagged_page(book_id, page_index):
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
                data, _ = await run_blocking(get_object, ph["storage_path"])
                if data:
                    refs.append(base64.b64encode(data).decode())
            except Exception:  # noqa: BLE001
                pass
    img, rev = await regenerate_page_image(book, page_index, refs)
    if not img:
        raise HTTPException(status_code=502, detail="Illustration could not be regenerated. Please try again.")
    img = await persist_image(book["_id"], img, str(page_index))
    flags = [f for f in book.get("review_flags", []) if f.get("page") != page_index]
    if not rev.get("ok", True):
        flags.append({"page": page_index, "issues": rev.get("issues", []), "regenerated": True, "resolved": False})
    update = {"review_flags": flags, "needs_review": any(not f.get("resolved", True) for f in flags), "reviewed": False}
    if page_index == 0:
        update["cover_image"] = img
    else:
        update[f"pages.{page_index - 1}.image_base64"] = img
        update[f"pages.{page_index - 1}.image_reviewed"] = rev.get("ok") is True
    await db.storybooks.update_one({"_id": book["_id"]}, {"$set": update})
    return {"ok": True, "page": page_index, "review": rev,
            "image": f"/api/admin/flagged/{book_id}/thumbnail/{page_index}", "needs_review": update["needs_review"]}


@admin_router.patch("/flagged/{book_id}")
async def review_flagged(book_id: str, body: dict, _=Depends(require_admin)):
    if not ObjectId.is_valid(book_id):
        raise HTTPException(status_code=400, detail="Invalid id")
    await db.storybooks.update_one(
        {"_id": ObjectId(book_id)},
        {"$set": {"reviewed": bool(body.get("reviewed", True)), "review_note": str(body.get("note", ""))[:500], "reviewed_at": utcnow_iso()}},
    )
    return {"ok": True}
