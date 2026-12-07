import asyncio
import logging
import os
import secrets
import uuid

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request

from auth import get_current_user
from database import db
from email_service import notify_order
from models import CheckoutPayload, CreatePrintOrderInput, PrintOrder, PrintOrderLineItem, ShippingAddress, utcnow_iso
from pdf_service import build_print_cover_pdf, build_print_interior_pdf, pdf_md5sum
from pricing import STORYBOOK_NAME, STORYBOOK_PAGE_COUNT, STORYBOOK_RETAIL_PRICE, STORYBOOK_STORY_PAGES, configured_pricing
from rpiprint_service import RpiConfigError, RpiPrintRejected, load_product_spec, rpiprint_service, webhook_url
from storage import APP_NAME, get_object, put_object, scrub_object

logger = logging.getLogger(__name__)

print_orders_router = APIRouter(prefix="/api", tags=["print-orders"])

ALLOWED_PAGE_COUNTS = {STORYBOOK_PAGE_COUNT}
PROVIDER = "rpiprint"
UNCONFIRMED_DETAIL = "We couldn't confirm your print order. Please contact support before trying again."
UNAVAILABLE_DETAIL = "Print ordering is currently unavailable. Please try again later."


def validate_shipping_address(address: ShippingAddress) -> None:
    if not address.street1.strip():
        raise ValueError("street1 is required")
    if not address.city.strip():
        raise ValueError("city is required")
    if not address.postcode.strip():
        raise ValueError("postcode is required")
    if len(address.country_code.strip()) != 2:
        raise ValueError("country_code must be 2 letters")
    if address.country_code.upper() == "US" and not address.state_code.strip():
        raise ValueError("state_code is required for US addresses")


def calculate_costs(page_count: int, quantity: int, unit_price: float = STORYBOOK_RETAIL_PRICE) -> dict:
    if page_count not in ALLOWED_PAGE_COUNTS:
        raise ValueError(f"page_count must be {STORYBOOK_PAGE_COUNT}")
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    return {
        "retail_unit_price": unit_price,
        "retail_total": round(unit_price * quantity, 2),
    }


def _asset_url(path: str, storage_result: dict, token: str) -> str:
    if storage_result.get("url"):
        return str(storage_result["url"])
    if storage_result.get("public_url"):
        return str(storage_result["public_url"])
    base = (os.environ.get("PRINT_ASSET_BASE_URL") or "").rstrip("/")
    if base:
        return f"{base}/{path}"
    # Fall back to serving the PDF through our own backend with a signed token.
    backend = (os.environ.get("BACKEND_PUBLIC_URL") or os.environ.get("REACT_APP_BACKEND_URL") or "").rstrip("/")
    if not backend:
        raise RuntimeError("No public asset URL: set PRINT_ASSET_BASE_URL or BACKEND_PUBLIC_URL")
    filename = path.rsplit("/", 1)[-1]
    kind = "cover" if filename.startswith("cover") else "interior"
    return f"{backend}/api/print-orders/assets/{kind}/{token}/{filename}"


async def _upload_pdf(path: str, data: bytes, token: str) -> tuple[str, str]:
    result = await asyncio.to_thread(put_object, path, data, "application/pdf")
    return _asset_url(path, result, token), pdf_md5sum(data)


def _require_webhook_secret(request: Request) -> None:
    configured = (os.environ.get("RPI_PRINT_WEBHOOK_SECRET") or "").strip()
    if not configured:
        raise HTTPException(status_code=503, detail="RPI Print webhook secret is not configured")
    sent = (request.query_params.get("token") or request.headers.get("x-rpi-webhook-secret") or "").strip()
    if not sent or not secrets.compare_digest(sent.encode(), configured.encode()):
        raise HTTPException(status_code=401, detail="Invalid RPI Print webhook secret")


def _serialize(doc: dict) -> dict:
    try:
        parsed = PrintOrder.from_mongo(doc)
        out = parsed.model_dump(by_alias=True) if parsed else dict(doc)
    except Exception:  # noqa: BLE001
        out = dict(doc)
    out["id"] = str(doc["_id"])
    return out


def _field(doc: dict, *names: str):
    """Return the first matching key value across camelCase/snake_case field names."""
    for name in names:
        if name in doc:
            return doc.get(name)
    return None


def _orders_by_owner_query(owner_id: str) -> dict:
    return {"$or": [{"customerId": owner_id}, {"customer_id": owner_id}]}


def _order_lookup_query(order_id: str, owner_id: str) -> dict:
    return {
        "$and": [
            {"$or": [{"orderId": order_id}, {"order_id": order_id}]},
            _orders_by_owner_query(owner_id),
        ]
    }


def _storybook_query(storybook_id: str) -> dict:
    return {"$or": [{"storybookId": storybook_id}, {"storybook_id": storybook_id}]}


def _provider_order_query(order_id: str) -> dict:
    return {"$or": [{"orderId": order_id}, {"order_id": order_id}, {"rpiOrderId": order_id}, {"rpi_order_id": order_id}]}


def _require_rpi_configured():
    try:
        spec = load_product_spec()
        rpiprint_service.authorization_header()
        return spec
    except (RpiConfigError, RuntimeError) as exc:
        logger.error("print ordering disabled: %s", exc)
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL)


def _shipping_classification() -> str:
    # Checkout charges standard shipping only, so faster classes are never requested by customers.
    return (os.environ.get("RPI_PRINT_SHIPPING_CLASSIFICATION") or "standard").strip()


def _cover_photo_ids(storybook: dict) -> tuple[str, str]:
    photo_ids = [p for p in (storybook.get("photo_ids") or []) if isinstance(p, str)]
    front = (storybook.get("front_cover_photo_id") or "").strip() or (photo_ids[0] if photo_ids else "")
    back = (storybook.get("back_cover_photo_id") or "").strip()
    if not back:
        others = [p for p in photo_ids if p != front]
        back = others[0] if others else front
    return front, back


async def _load_cover_photo(photo_id: str, owner_id: str) -> bytes:
    if not photo_id or not ObjectId.is_valid(photo_id):
        return b""
    doc = await db.photos.find_one({"_id": ObjectId(photo_id), "user_id": owner_id, "is_deleted": False})
    if not doc:
        return b""
    try:
        data, _ = await asyncio.to_thread(get_object, doc["storage_path"])
        return data or b""
    except Exception:  # noqa: BLE001
        logger.warning("could not load cover photo %s", photo_id)
        return b""


async def _release_claim(storybook_id, *paths: str) -> None:
    await db.storybooks.update_one(
        {"_id": storybook_id, "print_order_placed": True},
        {"$unset": {"print_order_placed": "", "approved_for_print": "", "approved_at": "", "approved_by": ""}},
    )
    for path in paths:
        await asyncio.to_thread(scrub_object, path)


@print_orders_router.post("/checkout", status_code=201)
async def checkout_and_submit_to_print(body: CheckoutPayload, current=Depends(get_current_user)):
    # Hosted Stripe checkout is reconciled by its signed webhook or authenticated status lookup.
    # Never accept an arbitrary successful payment belonging to another customer or book.
    if body.stripe_payment_id:
        transaction = await db.payment_transactions.find_one({
            "stripe_payment_intent_id": body.stripe_payment_id,
            "user_id": str(current["_id"]),
            "storybook_id": body.storybook_id,
            "payment_status": "paid",
        })
        if not transaction:
            raise HTTPException(status_code=402, detail="Payment not confirmed for this storybook")
    return await create_print_order(body, current=current)


@print_orders_router.post("/print-orders", status_code=201)
async def create_print_order(body: CreatePrintOrderInput, current=Depends(get_current_user)):
    if body.approved_for_print is not True:
        raise HTTPException(status_code=422, detail="Please explicitly approve the completed storybook for print")
    spec = _require_rpi_configured()
    try:
        validate_shipping_address(body.shipping_address)
        costs = calculate_costs(body.page_count, body.quantity)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if not ObjectId.is_valid(body.storybook_id):
        raise HTTPException(status_code=400, detail="Invalid storybook id")
    storybook = await db.storybooks.find_one({"_id": ObjectId(body.storybook_id)})
    if not storybook or storybook.get("user_id") != str(current["_id"]):
        raise HTTPException(status_code=404, detail="Storybook not found")
    if storybook.get("status", "ready") != "ready":
        raise HTTPException(status_code=409, detail="Storybook is still being created")
    if not storybook.get("is_paid"):
        raise HTTPException(status_code=402, detail="Please complete payment before placing a print order")
    if storybook.get("order_id"):
        payment_order = await db.orders.find_one({
            "_id": ObjectId(storybook["order_id"]),
            "user_id": str(current["_id"]),
            "storybook_id": body.storybook_id,
            "payment_status": "paid",
        })
        if not payment_order:
            raise HTTPException(status_code=402, detail="Payment not confirmed for this storybook")
        costs = {
            "retail_unit_price": payment_order["amount"],
            "retail_total": payment_order["amount"],
        }
    if storybook.get("is_preview"):
        raise HTTPException(status_code=409, detail="Please wait for your paid storybook illustrations before approving print")
    if storybook.get("needs_review") or any(
        not flag.get("resolved", True) for flag in storybook.get("review_flags", [])
    ):
        raise HTTPException(status_code=409, detail="Your storybook must pass illustration review before print")
    if storybook.get("page_count") != STORYBOOK_PAGE_COUNT or len(storybook.get("pages") or []) != STORYBOOK_STORY_PAGES:
        raise HTTPException(
            status_code=409,
            detail="This storybook was made in an earlier format that we no longer print. Please contact support.",
        )
    if any(not page.get("image_base64", "").strip() for page in storybook["pages"]):
        raise HTTPException(status_code=409, detail="Every story illustration must be complete before print")
    if body.quantity != 1:
        raise HTTPException(status_code=422, detail="Payment covers one printed copy")
    email = body.contact_email or current.get("email") or ""
    if not email:
        raise HTTPException(status_code=422, detail="A contact email is required for print orders")
    if not storybook.get("order_id"):
        price = storybook.get("paid_amount")
        if price is None:
            price = (await configured_pricing(db))["tiers"][0]["print_amount"] / 100
        costs = calculate_costs(body.page_count, body.quantity, float(price))

    owner_id = str(current["_id"])
    order_id = f"print-{uuid.uuid4().hex[:14]}"
    approved_at = utcnow_iso()
    revision = storybook.get("metadata_revision", 0)
    reserved = await db.storybooks.update_one(
        {"_id": storybook["_id"], "is_paid": True, "is_preview": {"$ne": True}, "status": "ready",
         "print_order_placed": {"$ne": True},
         "metadata_revision": revision if revision else {"$in": [None, 0]}},
        {"$set": {"print_order_placed": True, "approved_for_print": True,
                  "approved_at": approved_at, "approved_by": owner_id}},
    )
    if not reserved.modified_count:
        raise HTTPException(status_code=409, detail="This storybook changed or a print order has already been placed. Please refresh.")
    front_id, back_id = _cover_photo_ids(storybook)
    try:
        front_photo = await _load_cover_photo(front_id, owner_id)
        back_photo = front_photo if back_id == front_id else await _load_cover_photo(back_id, owner_id)
        interior_pdf = await asyncio.to_thread(build_print_interior_pdf, storybook, spec)
        cover_pdf = await asyncio.to_thread(build_print_cover_pdf, storybook, spec, front_photo, back_photo)
    except Exception:  # noqa: BLE001
        logger.exception("failed to build print PDFs")
        await _release_claim(storybook["_id"])
        raise HTTPException(status_code=502, detail="Could not prepare print files")
    interior_path = f"{APP_NAME}/print-orders/{order_id}/interior.pdf"
    cover_path = f"{APP_NAME}/print-orders/{order_id}/cover.pdf"
    asset_token = secrets.token_urlsafe(24)
    try:
        interior_url, interior_md5 = await _upload_pdf(interior_path, interior_pdf, asset_token)
        cover_url, cover_md5 = await _upload_pdf(cover_path, cover_pdf, asset_token)
    except Exception:  # noqa: BLE001
        logger.exception("failed to upload print PDFs")
        await _release_claim(storybook["_id"], interior_path, cover_path)
        raise HTTPException(status_code=502, detail="Could not prepare print files")

    line_item = PrintOrderLineItem(
        external_id=f"{order_id}-item-1",
        pod_package_id=spec.sku,
        sku=spec.sku,
        quantity=body.quantity,
        page_count=STORYBOOK_PAGE_COUNT,
        unit_price=costs["retail_unit_price"],
        total_price=costs["retail_total"],
        interior_source_url=interior_url,
        interior_source_md5sum=interior_md5,
        cover_source_url=cover_url,
        cover_source_md5sum=cover_md5,
    )
    address = body.shipping_address
    rpi_payload = {
        "currency": "USD",
        "shippingClassification": _shipping_classification(),
        "customerOrderId": order_id,
        "destination": {
            "name": address.name,
            "address1": address.street1,
            "address2": address.street2,
            "city": address.city,
            "state": address.state_code,
            "postal": address.postcode,
            "country": address.country_code.upper(),
            "phone": address.phone_number,
            "email": email,
        },
        "orderItems": [{
            "sku": spec.sku,
            "quantity": line_item.quantity,
            "retailPrice": f"{line_item.unit_price:.2f}",
            "itemDescription": f"{STORYBOOK_NAME} for {storybook.get('recipient_name', '')}".strip()[:120],
            "product": {
                "coverUrl": cover_url,
                "gutsUrl": interior_url,
            },
        }],
    }
    callback = webhook_url()
    if callback:
        rpi_payload["webhookUrl"] = callback

    order = PrintOrder(
        order_id=order_id,
        storybook_id=body.storybook_id,
        customer_id=owner_id,
        email=email,
        shipping_address=address,
        line_items=[line_item],
        provider=PROVIDER,
        approved_for_print=True,
        approved_at=approved_at,
        approved_by=owner_id,
        status="SUBMITTING",
        asset_token=asset_token,
        tracking_info={},
    )
    try:
        inserted = await db.print_orders.insert_one(order.to_mongo())
    except Exception:  # noqa: BLE001
        logger.exception("failed to persist print order %s before submission", order_id)
        await _release_claim(storybook["_id"], interior_path, cover_path)
        raise HTTPException(status_code=502, detail="Could not start your print order. Please try again.")

    try:
        rpi_resp = await asyncio.to_thread(rpiprint_service.create_order, rpi_payload)
    except RpiPrintRejected as exc:
        if exc.definitive:
            await notify_order(inserted.inserted_id, "REJECTED")
            await db.print_orders.delete_one({"_id": inserted.inserted_id})
            await _release_claim(storybook["_id"], interior_path, cover_path)
            logger.warning("rpi print rejected print order %s: %s", order_id, exc)
            if exc.auth_failure:
                raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL)
            raise HTTPException(status_code=502, detail="The print service rejected this order. Check your delivery details or contact support, then try again.")
        logger.error("ambiguous rpi print response for order %s: %s", order_id, exc)
        await db.print_orders.update_one(
            {"_id": inserted.inserted_id},
            {"$set": {"status": "NEEDS_REVIEW", "statusMessage": "Print service response was ambiguous", "updatedAt": utcnow_iso()}},
        )
        await notify_order(inserted.inserted_id, "NEEDS_REVIEW")
        raise HTTPException(status_code=502, detail=UNCONFIRMED_DETAIL)
    except Exception:  # noqa: BLE001
        logger.exception("failed to create rpi print order %s", order_id)
        await db.print_orders.update_one(
            {"_id": inserted.inserted_id},
            {"$set": {"status": "NEEDS_REVIEW", "statusMessage": "No confirmation received from print service", "updatedAt": utcnow_iso()}},
        )
        await notify_order(inserted.inserted_id, "NEEDS_REVIEW")
        raise HTTPException(status_code=502, detail=UNCONFIRMED_DETAIL)

    # A 2xx only means RPI received the order; it is validated asynchronously and may still
    # fail (reported through the webhook / status lookup), so never report it as confirmed here.
    snapshot = rpiprint_service.parse_order_state(rpi_resp) or {}
    rpi_order_id = snapshot.get("order_id") or order_id
    status = snapshot.get("status") or "SUBMITTED"
    await db.print_orders.update_one(
        {"_id": inserted.inserted_id},
        {"$set": {"rpiOrderId": rpi_order_id, "status": status, "statusMessage": snapshot.get("message", ""), "updatedAt": utcnow_iso()}},
    )
    await notify_order(inserted.inserted_id, status)
    return {
        "id": str(inserted.inserted_id),
        "orderId": order_id,
        "rpiOrderId": rpi_order_id,
        "provider": PROVIDER,
        "status": status,
        "costs": costs,
    }


@print_orders_router.get("/print-orders/{order_id}")
async def get_print_order(order_id: str, current=Depends(get_current_user)):
    doc = await db.print_orders.find_one(_order_lookup_query(order_id, str(current["_id"])))
    if not doc:
        raise HTTPException(status_code=404, detail="Print order not found")

    rpi_order_id = _field(doc, "rpiOrderId", "rpi_order_id")
    if rpi_order_id:
        try:
            latest = await asyncio.to_thread(rpiprint_service.get_order, _field(doc, "orderId", "order_id") or rpi_order_id)
            snapshot = rpiprint_service.parse_order_state(latest) or {}
            status = snapshot.get("status")
            current_tracking = _field(doc, "trackingInfo", "tracking_info") or {}
            latest_tracking = snapshot.get("tracking_info") or current_tracking
            if (status and status != doc.get("status")) or latest_tracking != current_tracking:
                update = {"status": status or doc.get("status"), "trackingInfo": latest_tracking, "updatedAt": utcnow_iso()}
                if snapshot.get("message"):
                    update["statusMessage"] = snapshot["message"]
                await db.print_orders.update_one({"_id": doc["_id"]}, {"$set": update})
                doc.update(update)
                await notify_order(doc["_id"], update["status"])
        except Exception:  # noqa: BLE001
            logger.warning("could not refresh rpi print status for order %s", order_id)
    return _serialize(doc)


@print_orders_router.get("/print-orders")
async def list_print_orders(storybook_id: str | None = None, current=Depends(get_current_user)):
    query = _orders_by_owner_query(str(current["_id"]))
    if storybook_id:
        query = {"$and": [query, _storybook_query(storybook_id)]}
    cursor = db.print_orders.find(query).sort("createdAt", -1)
    items = []
    async for doc in cursor:
        items.append(_serialize(doc))
    return items


@print_orders_router.post("/webhooks/rpiprint")
async def rpiprint_webhook(request: Request):
    _require_webhook_secret(request)
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook payload")
    event = rpiprint_service.parse_webhook(payload)
    if not event:
        return {"ok": True, "ignored": True}
    if not event.get("order_id"):
        raise HTTPException(status_code=400, detail="Webhook event missing order identifier")

    existing = await db.print_orders.find_one(_provider_order_query(event["order_id"]))
    if not existing:
        raise HTTPException(status_code=404, detail="Print order not found for webhook event")
    update = {"updatedAt": utcnow_iso()}
    if event.get("status"):
        update["status"] = event["status"]
    if event.get("message"):
        update["statusMessage"] = event["message"]
    if event.get("tracking_info"):
        update["trackingInfo"] = event["tracking_info"]
    result = await db.print_orders.update_one(_provider_order_query(event["order_id"]), {"$set": update})
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Print order not found for webhook event")
    if event.get("status"):
        from email_service import is_configured
        if is_configured():
            order = await db.print_orders.find_one(_provider_order_query(event["order_id"]))
            if order:
                await notify_order(order["_id"], event["status"])
    return {"ok": True}


@print_orders_router.post("/webhooks/printful")
async def printful_webhook_alias(request: Request):
    raise HTTPException(
        status_code=410,
        detail="Printful webhooks are no longer supported. RPI Print sends events to /api/webhooks/rpiprint.",
    )


@print_orders_router.post("/webhooks/printify")
async def printify_webhook_alias(request: Request):
    raise HTTPException(
        status_code=410,
        detail="Printify webhooks are no longer supported. RPI Print sends events to /api/webhooks/rpiprint.",
    )


@print_orders_router.post("/webhooks/prodigi")
async def prodigi_webhook_alias(request: Request):
    raise HTTPException(
        status_code=410,
        detail="Prodigi webhooks are no longer supported. RPI Print sends events to /api/webhooks/rpiprint.",
    )


@print_orders_router.get("/print-orders/assets/{kind}/{token}/{filename}")
async def serve_print_asset(kind: str, token: str, filename: str):
    """Serve a print PDF to RPI Print. The URL carries a signed random token (generated per
    order) so the file is only fetchable by whoever holds the exact order URL RPI was given."""
    if kind not in ("interior", "cover"):
        raise HTTPException(status_code=404, detail="Not found")
    order = await db.print_orders.find_one({"assetToken": token})
    if not order or not secrets.compare_digest(order.get("assetToken", ""), token):
        raise HTTPException(status_code=404, detail="Not found")
    order_id = order.get("orderId") or ""
    if filename not in ("interior.pdf", "cover.pdf"):
        raise HTTPException(status_code=404, detail="Not found")
    path = f"{APP_NAME}/print-orders/{order_id}/{filename}"
    try:
        data, content_type = await asyncio.to_thread(get_object, path)
    except Exception:  # noqa: BLE001
        logger.warning("print asset missing for order %s: %s", order_id, filename)
        raise HTTPException(status_code=404, detail="Not found")
    from fastapi.responses import Response
    return Response(content=data, media_type=content_type or "application/pdf")
