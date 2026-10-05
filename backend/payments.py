import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Optional

import stripe
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from auth import get_current_user
from config import configured_frontend_origins
from database import db
from email_service import send_order_confirmation
from pricing import STORYBOOK_PAGE_COUNT, current_storybook_price, tier_for_pages

logger = logging.getLogger(__name__)

stripe.api_key = (os.environ.get("STRIPE_SECRET_KEY") or "").strip()
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
TAX_MODE = "full"

payments_router = APIRouter(prefix="/api", tags=["payments"])


class CheckoutRequest(BaseModel):
    storybook_id: str
    origin_url: str


def _now():
    return datetime.now(timezone.utc).isoformat()


def _configured_frontend_origins() -> set[str]:
    return configured_frontend_origins()


def _safe_origin_url(origin_url: str) -> str:
    clean = (origin_url or "").strip().rstrip("/")
    if clean in _configured_frontend_origins():
        return clean
    fallback = (os.environ.get("FRONTEND_URL") or "").strip().rstrip("/")
    if fallback:
        return fallback
    raise HTTPException(status_code=400, detail="Invalid checkout origin URL")


def _require_stripe_configured():
    if stripe.api_key:
        return
    raise HTTPException(
        status_code=503,
        detail="Payments are not configured. Set STRIPE_SECRET_KEY and redeploy.",
    )


def _create_session(kwargs: dict):
    if TAX_MODE == "full":
        try:
            return stripe.checkout.Session.create(**kwargs, managed_payments={"enabled": True})
        except stripe.error.InvalidRequestError:
            pass
    if TAX_MODE in ("full", "calc_only"):
        try:
            return stripe.checkout.Session.create(
                **kwargs, automatic_tax={"enabled": True}, billing_address_collection="required"
            )
        except stripe.error.InvalidRequestError:
            pass
    return stripe.checkout.Session.create(**kwargs)


async def _mark_paid(session_id: str, payment_intent: Optional[str] = None):
    payment_update = await db.payment_transactions.update_one(
        {"session_id": session_id, "payment_status": {"$ne": "paid"}},
        {"$set": {"status": "completed", "payment_status": "paid",
                  "stripe_payment_intent_id": payment_intent, "updated_at": _now()}},
    )
    transaction = await db.payment_transactions.find_one({"session_id": session_id, "payment_status": "paid"})
    if not transaction:
        return
    order = await db.orders.find_one({"session_id": session_id})
    if not order:
        return
    paid_at = order.get("paid_at") or _now()
    await db.orders.update_one(
        {"_id": order["_id"]},
        {"$set": {"status": "paid", "payment_status": "paid", "paid_at": paid_at, "updated_at": _now()}},
    )
    await db.storybooks.update_one(
        {"_id": ObjectId(order["storybook_id"])},
        {"$set": {
            "is_paid": True,
            "paid_at": paid_at,
            "order_id": str(order["_id"]),
            **({"paid_amount": order["amount"]} if order.get("amount") is not None else {}),
        }},
    )
    if payment_update.modified_count:
        user_id = order.get("user_id", "")
        user = await db.users.find_one({"_id": ObjectId(user_id)}) if ObjectId.is_valid(user_id) else None
        if user and user.get("email"):
            await asyncio.to_thread(
                send_order_confirmation,
                user["email"],
                str(order["_id"]),
                order.get("storybook_title", ""),
            )
    # Import after startup: server mounts this router and owns background generation tasks.
    from server import schedule_paid_completion
    await schedule_paid_completion(ObjectId(order["storybook_id"]))


@payments_router.post("/payments/checkout")
async def create_checkout(req: CheckoutRequest, current=Depends(get_current_user)):
    _require_stripe_configured()
    try:
        book = await db.storybooks.find_one({"_id": ObjectId(req.storybook_id)})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid storybook id")
    if not book or book.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Storybook not found")
    if book.get("status", "ready") != "ready":
        raise HTTPException(status_code=409, detail="Storybook is still being created")
    if book.get("is_paid"):
        raise HTTPException(status_code=409, detail="This storybook has already been purchased")

    try:
        tier = tier_for_pages(book.get("page_count") or len(book.get("pages", [])))
    except ValueError:
        raise HTTPException(
            status_code=409,
            detail=f"This storybook was made in an earlier format. Please create a new {STORYBOOK_PAGE_COUNT}-page Storybook to order a printed copy.",
        )
    tier = {**tier, "print_amount": int(round(await current_storybook_price() * 100))}
    addons: list[str] = []
    line_items = [{
        "price_data": {
            "currency": "usd",
            "unit_amount": tier["print_amount"],
            "product_data": {"name": f"Stories We Wrote — {tier['name']} ({tier['pages']} pages, printed, standard shipping included)"},
        },
        "quantity": 1,
    }]
    amount = tier["print_amount"]

    order_doc = {
        "user_id": str(current["_id"]),
        "storybook_id": req.storybook_id,
        "storybook_title": book.get("title", ""),
        "recipient_name": book.get("recipient_name", ""),
        "tier_id": tier["id"],
        "tier_name": tier["name"],
        "page_count": tier["pages"],
        "addons": addons,
        "amount": amount / 100,
        "currency": "usd",
        "status": "initiated",
        "payment_status": "pending",
        "created_at": _now(),
        "updated_at": _now(),
    }
    order_res = await db.orders.insert_one(order_doc)
    order_id = str(order_res.inserted_id)

    origin_url = _safe_origin_url(req.origin_url)
    kwargs = dict(
        line_items=line_items,
        mode="payment",
        success_url=f"{origin_url}/payment/success?session_id={{CHECKOUT_SESSION_ID}}&book={req.storybook_id}",
        cancel_url=f"{origin_url}/checkout/{req.storybook_id}?cancelled=1",
        metadata={"user_id": str(current["_id"]), "storybook_id": req.storybook_id, "order_id": order_id},
    )
    try:
        session = _create_session(kwargs)
    except stripe.error.StripeError as exc:
        await db.orders.update_one({"_id": order_res.inserted_id}, {"$set": {"status": "failed", "updated_at": _now()}})
        logger.exception("stripe checkout failed")
        raise HTTPException(status_code=502, detail="Our payment provider could not start checkout. Please try again.")

    await db.orders.update_one({"_id": order_res.inserted_id}, {"$set": {"session_id": session.id}})
    await db.payment_transactions.insert_one({
        "session_id": session.id, "user_id": str(current["_id"]), "order_id": order_id,
        "storybook_id": req.storybook_id, "amount": amount / 100, "currency": "usd",
        "status": "initiated", "payment_status": "pending", "created_at": _now(), "updated_at": _now(),
    })
    return {"checkout_url": session.url, "session_id": session.id, "order_id": order_id}


@payments_router.get("/payments/status/{session_id}")
async def payment_status(session_id: str, current=Depends(get_current_user)):
    record = await db.payment_transactions.find_one({"session_id": session_id})
    if not record or record.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Transaction not found")
    if record.get("payment_status") not in {"paid", "failed", "expired", "refunded"}:
        _require_stripe_configured()
        try:
            s = stripe.checkout.Session.retrieve(session_id)
            if s.payment_status == "paid":
                await _mark_paid(session_id, s.payment_intent)
                record = await db.payment_transactions.find_one({"session_id": session_id})
        except stripe.error.StripeError:
            logger.exception("stripe payment status lookup failed")
            raise HTTPException(status_code=502, detail="Our payment provider could not confirm this checkout yet. Please try again.")
    elif record.get("payment_status") == "paid":
        await _mark_paid(session_id, record.get("stripe_payment_intent_id"))
    return {"session_id": record["session_id"], "status": record["status"],
            "payment_status": record["payment_status"], "storybook_id": record.get("storybook_id")}


@payments_router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    if not STRIPE_WEBHOOK_SECRET:
        logger.warning("stripe webhook received but STRIPE_WEBHOOK_SECRET is not configured; ignoring")
        raise HTTPException(status_code=503, detail="Webhook not configured")
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, STRIPE_WEBHOOK_SECRET)
    except (stripe.error.SignatureVerificationError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid signature")
    obj, t = event["data"]["object"], event["type"]
    if t in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        if obj.get("payment_status") == "paid":
            await _mark_paid(obj["id"], obj.get("payment_intent"))
    elif t in ("checkout.session.async_payment_failed", "checkout.session.expired"):
        st = "failed" if "failed" in t else "expired"
        await db.payment_transactions.update_one({"session_id": obj["id"]}, {"$set": {"status": st, "payment_status": st, "updated_at": _now()}})
        await db.orders.update_one({"session_id": obj["id"]}, {"$set": {"status": st, "payment_status": st, "updated_at": _now()}})
    elif t == "charge.refunded":
        pi = obj.get("payment_intent")
        await db.payment_transactions.update_one({"stripe_payment_intent_id": pi}, {"$set": {"status": "refunded", "payment_status": "refunded", "updated_at": _now()}})
        tx = await db.payment_transactions.find_one({"stripe_payment_intent_id": pi})
        if tx:
            await db.orders.update_one({"session_id": tx["session_id"]}, {"$set": {"status": "refunded", "payment_status": "refunded", "updated_at": _now()}})
            await db.storybooks.update_one({"_id": ObjectId(tx["storybook_id"])}, {"$set": {"is_paid": False}})
    return {"status": "ok"}


@payments_router.get("/orders")
async def list_orders(current=Depends(get_current_user)):
    cursor = db.orders.find({"user_id": str(current["_id"])}).sort("created_at", -1)
    items = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        items.append(doc)
    return items
