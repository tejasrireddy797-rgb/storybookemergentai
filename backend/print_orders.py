import asyncio
import logging
import os
import secrets
import uuid

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request

from auth import get_current_user
from database import db
from models import CreatePrintOrderInput, PrintOrder, PrintOrderLineItem, ShippingAddress, utcnow_iso
from pdf_service import build_print_cover_pdf, build_print_interior_pdf, pdf_md5sum
from pricing import PRINT_PROVIDER_BASE_PRICE, PRINT_RETAIL_PRICE_BY_PAGE_COUNT, PRINT_SHIPPING_PRICE
from printful_service import printful_service
from storage import APP_NAME, put_object, scrub_object

logger = logging.getLogger(__name__)

print_orders_router = APIRouter(prefix="/api", tags=["print-orders"])

ALLOWED_PAGE_COUNTS = {5, 10, 15, 20}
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


def calculate_costs(page_count: int, quantity: int) -> dict:
    if page_count not in ALLOWED_PAGE_COUNTS:
        raise ValueError(f"page_count must be one of {sorted(ALLOWED_PAGE_COUNTS)}")
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    retail_unit = PRINT_RETAIL_PRICE_BY_PAGE_COUNT[page_count]
    provider_total = round(PRINT_PROVIDER_BASE_PRICE + PRINT_SHIPPING_PRICE, 2)
    return {
        "base_price": PRINT_PROVIDER_BASE_PRICE,
        "shipping_price": PRINT_SHIPPING_PRICE,
        "provider_total": provider_total,
        "retail_margin": round(retail_unit - provider_total, 2),
        "retail_unit_price": retail_unit,
        "retail_total": round(retail_unit * quantity, 2),
    }


def _asset_url(path: str, storage_result: dict) -> str:
    if storage_result.get("url"):
        return str(storage_result["url"])
    if storage_result.get("public_url"):
        return str(storage_result["public_url"])
    base = (os.environ.get("PRINT_ASSET_BASE_URL") or "").rstrip("/")
    if not base:
        raise RuntimeError("PRINT_ASSET_BASE_URL is required when storage does not return a public URL")
    return f"{base}/{path}"


async def _upload_pdf(path: str, data: bytes) -> tuple[str, str]:
    result = await asyncio.to_thread(put_object, path, data, "application/pdf")
    return _asset_url(path, result), pdf_md5sum(data)


def _require_webhook_secret(request: Request) -> None:
    configured = (os.environ.get("PRINTFUL_WEBHOOK_SECRET") or "").strip()
    if not configured:
        raise HTTPException(status_code=503, detail="Printful webhook secret is not configured")
    sent = (
        request.headers.get("x-printful-webhook-secret")
        or request.headers.get("x-printify-webhook-secret")
        or ""
    ).strip()
    if not sent or not secrets.compare_digest(sent, configured):
        raise HTTPException(status_code=401, detail="Invalid Printful webhook secret")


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


def _job_or_order_query(job_id: str, order_id: str) -> dict:
    if job_id:
        return {
            "$or": [
                {"printfulOrderId": job_id},
                {"printful_order_id": job_id},
                {"printifyOrderId": job_id},
                {"printify_order_id": job_id},
                {"prodigiJobId": job_id},
                {"prodigi_job_id": job_id},
            ]
        }
    return {"$or": [{"orderId": order_id}, {"order_id": order_id}]}


def _extract_printful_order_id(payload: dict) -> str:
    if not isinstance(payload, dict):
        return ""
    direct = payload.get("id") or payload.get("order_id")
    if direct:
        return str(direct)
    data = payload.get("data")
    if isinstance(data, dict):
        nested = data.get("id") or data.get("order_id")
        if nested:
            return str(nested)
    resource = payload.get("resource")
    if isinstance(resource, dict) and resource.get("id"):
        return str(resource["id"])
    return ""


def _split_name(full_name: str) -> tuple[str, str]:
    parts = [part for part in full_name.strip().split(" ") if part]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _require_printful_configured() -> None:
    required = ("PRINTFUL_API_KEY", "PRINTFUL_PRODUCT_ID", "PRINTFUL_VARIANT_ID")
    if all((os.environ.get(name) or "").strip() for name in required):
        return
    raise HTTPException(
        status_code=503,
        detail="Print ordering is currently unavailable. Please try again later.",
    )


def _map_shipping_level(level: str) -> str:
    normalized = (level or "").strip().upper()
    return {
        "MAIL": "STANDARD",
        "STANDARD": "STANDARD",
        "BUDGET": "STANDARD",
        "EXPRESS": "EXPRESS",
        "PRIORITY": "EXPRESS",
        "OVERNIGHT": "EXPRESS",
    }.get(normalized, "STANDARD")


@print_orders_router.post("/print-orders", status_code=201)
async def create_print_order(body: CreatePrintOrderInput, current=Depends(get_current_user)):
    _require_printful_configured()
    if body.quantity != 1:
        raise HTTPException(status_code=422, detail="This purchase includes exactly one printed storybook")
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
    if storybook.get("page_count") != body.page_count:
        raise HTTPException(status_code=422, detail="Selected page count does not match storybook")
    existing_order = await db.print_orders.find_one({
        "$and": [
            _storybook_query(body.storybook_id),
            _orders_by_owner_query(str(current["_id"])),
            {"status": {"$nin": ["canceled", "cancelled", "failed", "CANCELED", "CANCELLED", "FAILED"]}},
        ]
    })
    if existing_order:
        raise HTTPException(status_code=409, detail="A print order has already been placed for this storybook")
    retryable_order = await db.print_orders.find_one({
        "$and": [
            _storybook_query(body.storybook_id),
            _orders_by_owner_query(str(current["_id"])),
            {"status": {"$in": ["canceled", "cancelled", "failed", "CANCELED", "CANCELLED", "FAILED"]}},
        ]
    })
    if retryable_order:
        await db.storybooks.update_one(
            {"_id": ObjectId(body.storybook_id)},
            {"$set": {"print_order_claimed": False}},
        )
    claim = await db.storybooks.update_one(
        {
            "_id": ObjectId(body.storybook_id),
            "user_id": str(current["_id"]),
            "is_paid": True,
            "print_order_claimed": {"$ne": True},
        },
        {"$set": {"print_order_claimed": True}},
    )
    if claim.modified_count != 1:
        raise HTTPException(status_code=409, detail="A print order has already been placed for this storybook")

    order_id = f"print-{uuid.uuid4().hex[:14]}"
    cover_width, cover_height = (43 * 28.3464567), (21 * 28.3464567)
    interior_path = f"{APP_NAME}/print-orders/{order_id}/interior.pdf"
    cover_path = f"{APP_NAME}/print-orders/{order_id}/cover.pdf"
    try:
        interior_pdf = await asyncio.to_thread(build_print_interior_pdf, storybook, body.page_count)
        cover_pdf = await asyncio.to_thread(build_print_cover_pdf, storybook, cover_width, cover_height)
        interior_url, interior_md5 = await _upload_pdf(interior_path, interior_pdf)
        cover_url, cover_md5 = await _upload_pdf(cover_path, cover_pdf)
    except Exception:  # noqa: BLE001
        await db.storybooks.update_one(
            {"_id": ObjectId(body.storybook_id)},
            {"$set": {"print_order_claimed": False}},
        )
        logger.exception("failed to upload print PDFs")
        raise HTTPException(status_code=502, detail="Could not prepare print files")

    product_id = (os.environ.get("PRINTFUL_PRODUCT_ID") or "").strip()
    variant_id = (os.environ.get("PRINTFUL_VARIANT_ID") or "").strip()
    line_item = PrintOrderLineItem(
        external_id=f"{order_id}-item-1",
        pod_package_id=product_id,
        quantity=body.quantity,
        page_count=body.page_count,
        unit_price=costs["retail_unit_price"],
        total_price=costs["retail_total"],
        interior_source_url=interior_url,
        interior_source_md5sum=interior_md5,
        cover_source_url=cover_url,
        cover_source_md5sum=cover_md5,
    )
    try:
        variant_id_int = int(variant_id)
    except ValueError:
        await db.storybooks.update_one(
            {"_id": ObjectId(body.storybook_id)},
            {"$set": {"print_order_claimed": False}},
        )
        raise HTTPException(status_code=503, detail="Print ordering is currently unavailable. Please try again later.")
    shipping = _map_shipping_level(body.shipping_level)
    merchandise_total = round(line_item.unit_price * line_item.quantity, 2)

    printful_payload = {
        "external_id": order_id,
        "recipient": {
            "name": body.shipping_address.name,
            "email": body.contact_email or current.get("email") or "",
            "phone": body.shipping_address.phone_number,
            "country_code": body.shipping_address.country_code.upper(),
            "state_code": body.shipping_address.state_code,
            "address1": body.shipping_address.street1,
            "address2": body.shipping_address.street2,
            "city": body.shipping_address.city,
            "zip": body.shipping_address.postcode,
        },
        "items": [{
            "external_id": line_item.external_id,
            "sync_variant_id": variant_id_int,
            "quantity": line_item.quantity,
            "files": [
                {"type": "cover", "url": line_item.cover_source_url},
                {"type": "interior", "url": line_item.interior_source_url},
            ],
        }],
        "shipping": shipping,
        "retail_costs": {
            "currency": "USD",
            "subtotal": f"{merchandise_total:.2f}",
            "shipping": "0.00",
            "tax": "0.00",
        },
    }
    if not printful_payload["recipient"]["email"]:
        await db.storybooks.update_one(
            {"_id": ObjectId(body.storybook_id)},
            {"$set": {"print_order_claimed": False}},
        )
        raise HTTPException(status_code=422, detail="A contact email is required for print orders")

    try:
        printful_resp = await asyncio.to_thread(printful_service.create_order, printful_payload)
    except Exception:  # noqa: BLE001
        await asyncio.to_thread(scrub_object, interior_path)
        await asyncio.to_thread(scrub_object, cover_path)
        await db.storybooks.update_one(
            {"_id": ObjectId(body.storybook_id)},
            {"$set": {"print_order_claimed": False}},
        )
        logger.exception("failed to create printful order")
        raise HTTPException(status_code=502, detail="Printful print service is unavailable")

    job_id = _extract_printful_order_id(printful_resp)
    if not job_id:
        await asyncio.to_thread(scrub_object, interior_path)
        await asyncio.to_thread(scrub_object, cover_path)
        logger.error("printful response missing order id: %s", printful_resp)
        raise HTTPException(status_code=502, detail="Printful response did not include an order ID")
    status = str(printful_resp.get("status") or "pending")
    order = PrintOrder(
        order_id=order_id,
        storybook_id=body.storybook_id,
        customer_id=str(current["_id"]),
        email=body.contact_email or current.get("email", ""),
        shipping_address=body.shipping_address,
        line_items=[line_item],
        printful_order_id=job_id,
        status=status,
        tracking_info={},
        updated_at=utcnow_iso(),
    )
    inserted = await db.print_orders.insert_one(order.to_mongo())
    return {
        "id": str(inserted.inserted_id),
        "orderId": order.order_id,
        "printfulOrderId": order.printful_order_id,
        "status": order.status,
        "costs": costs,
    }


@print_orders_router.get("/print-orders/{order_id}")
async def get_print_order(order_id: str, current=Depends(get_current_user)):
    doc = await db.print_orders.find_one(_order_lookup_query(order_id, str(current["_id"])))
    if not doc:
        raise HTTPException(status_code=404, detail="Print order not found")

    job_id = _field(doc, "printfulOrderId", "printful_order_id", "printifyOrderId", "printify_order_id", "prodigiJobId", "prodigi_job_id")
    if job_id:
        try:
            latest = await asyncio.to_thread(printful_service.get_order, job_id)
            snapshot = printful_service.parse_order_state(latest) or {}
            status = snapshot.get("status")
            latest_tracking = snapshot.get("tracking_info") or (_field(doc, "trackingInfo", "tracking_info") or {})
            if (status and status != doc.get("status")) or latest_tracking != (_field(doc, "trackingInfo", "tracking_info") or {}):
                await db.print_orders.update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"status": status or doc.get("status"), "trackingInfo": latest_tracking, "updatedAt": utcnow_iso()}},
                )
                doc["status"] = status or doc.get("status")
                doc["trackingInfo"] = latest_tracking
        except Exception:  # noqa: BLE001
            logger.warning("could not refresh printful status for order %s", order_id)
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


@print_orders_router.post("/webhooks/printful")
async def printful_webhook(request: Request):
    _require_webhook_secret(request)
    payload = await request.json()
    event = printful_service.parse_status_event(payload)
    if not event:
        return {"ok": True, "ignored": True}
    if not event.get("order_id") and not event.get("external_id"):
        raise HTTPException(status_code=400, detail="Webhook event missing order identifier")

    query = _job_or_order_query(event["order_id"], event["external_id"])
    result = await db.print_orders.update_one(
        query,
        {
            "$set": {
                "status": event["status"] or "UPDATED",
                "trackingInfo": event["tracking_info"],
                "tracking": event["tracking_info"],
                "updatedAt": utcnow_iso(),
            }
        },
    )
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Print order not found for webhook event")
    return {"ok": True}


@print_orders_router.post("/webhooks/printify")
async def printify_webhook_alias(request: Request):
    raise HTTPException(
        status_code=410,
        detail="Printify webhooks are no longer supported. Configure Printful to send events to /api/webhooks/printful.",
    )


@print_orders_router.post("/webhooks/prodigi")
async def prodigi_webhook_alias(request: Request):
    return await printful_webhook(request)
