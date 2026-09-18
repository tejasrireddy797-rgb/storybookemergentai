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
from prodigi_service import prodigi_service
from storage import APP_NAME, put_object, scrub_object

logger = logging.getLogger(__name__)

print_orders_router = APIRouter(prefix="/api", tags=["print-orders"])

ALLOWED_PAGE_COUNTS = {5, 10, 15, 20}
RETAIL_PRICE_BY_PAGE_COUNT = {
    5: 24.99,
    10: 34.99,
    15: 44.99,
    20: 54.99,
}
PRODIGI_BASE_PRICE = 13.00
STANDARD_SHIPPING = 7.60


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
    retail_unit = RETAIL_PRICE_BY_PAGE_COUNT[page_count]
    return {
        "base_price": PRODIGI_BASE_PRICE,
        "shipping_price": STANDARD_SHIPPING,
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
    configured = (os.environ.get("PRODIGI_WEBHOOK_SECRET") or "").strip()
    if not configured:
        raise HTTPException(status_code=503, detail="Prodigi webhook secret is not configured")
    sent = (request.headers.get("x-prodigi-webhook-secret") or "").strip()
    if not sent or not secrets.compare_digest(sent, configured):
        raise HTTPException(status_code=401, detail="Invalid Prodigi webhook secret")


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
        return {"$or": [{"prodigiJobId": job_id}, {"prodigi_job_id": job_id}]}
    return {"$or": [{"orderId": order_id}, {"order_id": order_id}]}


def _extract_prodigi_job_id(payload: dict) -> str:
    if not isinstance(payload, dict):
        return ""
    direct = payload.get("id") or payload.get("job_id")
    if direct:
        return str(direct)
    data = payload.get("data")
    if isinstance(data, dict):
        nested = data.get("id") or data.get("job_id") or data.get("print_job_id")
        if nested:
            return str(nested)
    pj = payload.get("print_job")
    if isinstance(pj, dict):
        nested = pj.get("id") or pj.get("job_id") or pj.get("print_job_id")
        if nested:
            return str(nested)
    return ""


def _extract_cover_dimensions_pt(payload: dict) -> tuple[float, float] | None:
    if not isinstance(payload, dict):
        return None
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    width = data.get("width") or data.get("cover_width") or data.get("width_pt")
    height = data.get("height") or data.get("cover_height") or data.get("height_pt")
    if isinstance(data.get("dimensions"), dict):
        width = width or data["dimensions"].get("width")
        height = height or data["dimensions"].get("height")
    try:
        width_val = float(width)
        height_val = float(height)
        if width_val > 0 and height_val > 0:
            return width_val, height_val
    except (TypeError, ValueError):
        return None
    return None


def _require_prodigi_configured() -> None:
    if (os.environ.get("PRODIGI_API_KEY") or "").strip():
        return
    raise HTTPException(
        status_code=503,
        detail="Print ordering is currently unavailable. Please try again later.",
    )


@print_orders_router.post("/print-orders", status_code=201)
async def create_print_order(body: CreatePrintOrderInput, current=Depends(get_current_user)):
    _require_prodigi_configured()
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

    order_id = f"print-{uuid.uuid4().hex[:14]}"
    cover_width, cover_height = (43 * 28.3464567), (21 * 28.3464567)
    try:
        cover_dims = await asyncio.to_thread(prodigi_service.get_cover_dimensions, {"sku": os.environ.get("PRODIGI_SKU", "BOOK-FE-8_3-SQ-HARD-MHK"), "pages": body.page_count})
        parsed = _extract_cover_dimensions_pt(cover_dims)
        if parsed:
            cover_width, cover_height = parsed
    except Exception:  # noqa: BLE001
        logger.warning("could not fetch cover dimensions from prodigi; using defaults")
    interior_pdf = await asyncio.to_thread(build_print_interior_pdf, storybook, body.page_count)
    cover_pdf = await asyncio.to_thread(build_print_cover_pdf, storybook, cover_width, cover_height)
    interior_path = f"{APP_NAME}/print-orders/{order_id}/interior.pdf"
    cover_path = f"{APP_NAME}/print-orders/{order_id}/cover.pdf"
    try:
        interior_url, interior_md5 = await _upload_pdf(interior_path, interior_pdf)
        cover_url, cover_md5 = await _upload_pdf(cover_path, cover_pdf)
    except Exception:  # noqa: BLE001
        logger.exception("failed to upload print PDFs")
        raise HTTPException(status_code=502, detail="Could not prepare print files")

    sku = os.environ.get("PRODIGI_SKU", "BOOK-FE-8_3-SQ-HARD-MHK")
    line_item = PrintOrderLineItem(
        external_id=f"{order_id}-item-1",
        pod_package_id=sku,
        quantity=body.quantity,
        page_count=body.page_count,
        unit_price=costs["retail_unit_price"],
        total_price=costs["retail_total"],
        interior_source_url=interior_url,
        interior_source_md5sum=interior_md5,
        cover_source_url=cover_url,
        cover_source_md5sum=cover_md5,
    )
    prodigi_payload = {
        "external_id": order_id,
        "contact_email": body.contact_email or current.get("email") or os.environ.get("PRODIGI_CONTACT_EMAIL", ""),
        "shipping_level": body.shipping_level,
        "line_items": [{
            "external_id": line_item.external_id,
            "pod_package_id": line_item.pod_package_id,
            "quantity": line_item.quantity,
            "interior": {"source_url": line_item.interior_source_url, "source_md5sum": line_item.interior_source_md5sum},
            "cover": {"source_url": line_item.cover_source_url, "source_md5sum": line_item.cover_source_md5sum},
        }],
        "shipping_address": body.shipping_address.model_dump(),
    }
    if not prodigi_payload["contact_email"]:
        raise HTTPException(status_code=422, detail="A contact email is required for print orders")

    try:
        prodigi_resp = await asyncio.to_thread(prodigi_service.create_print_job, prodigi_payload)
    except Exception:  # noqa: BLE001
        await asyncio.to_thread(scrub_object, interior_path)
        await asyncio.to_thread(scrub_object, cover_path)
        logger.exception("failed to create prodigi print job")
        raise HTTPException(status_code=502, detail="Prodigi print service is unavailable")

    job_id = _extract_prodigi_job_id(prodigi_resp)
    if not job_id:
        await asyncio.to_thread(scrub_object, interior_path)
        await asyncio.to_thread(scrub_object, cover_path)
        logger.error("prodigi response missing job id: %s", prodigi_resp)
        raise HTTPException(status_code=502, detail="Prodigi response did not include a print job ID")
    status = str(prodigi_resp.get("status") or "CREATED")
    order = PrintOrder(
        order_id=order_id,
        storybook_id=body.storybook_id,
        customer_id=str(current["_id"]),
        email=body.contact_email or current.get("email", ""),
        shipping_address=body.shipping_address,
        line_items=[line_item],
        prodigi_job_id=job_id,
        status=status,
        tracking_info={},
        updated_at=utcnow_iso(),
    )
    inserted = await db.print_orders.insert_one(order.to_mongo())
    return {
        "id": str(inserted.inserted_id),
        "orderId": order.order_id,
        "prodigiJobId": order.prodigi_job_id,
        "status": order.status,
        "costs": costs,
    }


@print_orders_router.get("/print-orders/{order_id}")
async def get_print_order(order_id: str, current=Depends(get_current_user)):
    doc = await db.print_orders.find_one(_order_lookup_query(order_id, str(current["_id"])))
    if not doc:
        raise HTTPException(status_code=404, detail="Print order not found")

    job_id = _field(doc, "prodigiJobId", "prodigi_job_id")
    if job_id:
        try:
            latest = await asyncio.to_thread(prodigi_service.get_print_job, job_id)
            status = latest.get("status")
            latest_tracking = (
                latest.get("tracking")
                if "tracking" in latest
                else latest.get("tracking_info")
                if "tracking_info" in latest
                else (_field(doc, "trackingInfo", "tracking_info") or {})
            )
            if (status and status != doc.get("status")) or latest_tracking != (_field(doc, "trackingInfo", "tracking_info") or {}):
                await db.print_orders.update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"status": status or doc.get("status"), "trackingInfo": latest_tracking, "updatedAt": utcnow_iso()}},
                )
                doc["status"] = status or doc.get("status")
                doc["trackingInfo"] = latest_tracking
        except Exception:  # noqa: BLE001
            logger.warning("could not refresh prodigi status for order %s", order_id)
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


@print_orders_router.post("/webhooks/prodigi")
async def prodigi_webhook(request: Request):
    _require_webhook_secret(request)
    payload = await request.json()
    event = prodigi_service.parse_status_event(payload)
    if not event:
        return {"ok": True, "ignored": True}
    if not event.get("job_id") and not event.get("external_id"):
        raise HTTPException(status_code=400, detail="Webhook event missing job/order identifier")

    query = _job_or_order_query(event["job_id"], event["external_id"])
    await db.print_orders.update_one(
        query,
        {"$set": {"status": event["status"] or "UPDATED", "trackingInfo": event["tracking_info"], "updatedAt": utcnow_iso()}},
    )
    return {"ok": True}
