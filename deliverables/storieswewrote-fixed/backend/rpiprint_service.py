"""RPI Print (https://docs.api.rpiprint.com) fulfillment client and product spec.

Credentials, the product SKU and the SKU's print template geometry are read ONLY
from backend environment variables. Nothing here guesses vendor dimensions: if the
template values for the configured SKU are missing or inconsistent, print ordering
is disabled with a clear configuration error instead of submitting
non-conforming PDFs.
"""
import base64
import logging
import math
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import requests

from pricing import STORYBOOK_PAGE_COUNT

logger = logging.getLogger(__name__)

POINTS_PER_INCH = 72.0
DEFAULT_API_BASE_URL = "https://open.api.rpiprint.com"
DEFAULT_SAFE_MARGIN_IN = 0.5

CREDENTIAL_ENV_VARS = ("RPI_PRINT_API_KEY", "RPI_PRINT_SHARED_SECRET", "RPI_PRINT_PRODUCT_SKU")
SPEC_ENV_VARS = (
    "RPI_PRINT_SKU_PAGE_COUNT",
    "RPI_PRINT_INTERIOR_WIDTH_IN",
    "RPI_PRINT_INTERIOR_HEIGHT_IN",
    "RPI_PRINT_INTERIOR_BLEED_IN",
    "RPI_PRINT_COVER_WIDTH_IN",
    "RPI_PRINT_COVER_HEIGHT_IN",
    "RPI_PRINT_COVER_BLEED_IN",
    "RPI_PRINT_SPINE_WIDTH_IN",
)
REQUIRED_ENV_VARS = CREDENTIAL_ENV_VARS + SPEC_ENV_VARS
WEBHOOK_ENV_VARS = ("RPI_PRINT_WEBHOOK_URL", "RPI_PRINT_WEBHOOK_SECRET")

# Order states after which RPI will not print the order.
FAILED_STATES = {"FAILED", "CANCELLED", "CANCELED", "REJECTED", "EXCEPTION", "ERROR"}


class RpiConfigError(RuntimeError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("RPI Print is not configured: " + "; ".join(problems))


class RpiPrintRejected(RuntimeError):
    """RPI answered with an HTTP error status."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(message)

    @property
    def definitive(self) -> bool:
        """True only when RPI certainly did NOT store the order.

        Timeouts (408), conflicts / duplicate customerOrderId (409 or duplicate wording)
        and server errors are ambiguous: the order may exist, so the caller must keep
        the paid claim instead of letting the customer submit a second order.
        """
        if self.status_code in (408, 409) or self.status_code >= 500:
            return False
        text = str(self).lower()
        if "duplicate" in text or "already exist" in text:
            return False
        return 400 <= self.status_code < 500

    @property
    def auth_failure(self) -> bool:
        return self.status_code in (401, 403)


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def missing_env_vars() -> list[str]:
    return [name for name in REQUIRED_ENV_VARS if not _env(name)]


def missing_webhook_env_vars() -> list[str]:
    return [name for name in WEBHOOK_ENV_VARS if not _env(name)]


@dataclass(frozen=True)
class RpiProductSpec:
    """Geometry of the configured SKU's print template, in PDF points."""

    sku: str
    page_count: int
    interior_width: float
    interior_height: float
    interior_bleed: float
    cover_width: float
    cover_height: float
    cover_bleed: float
    spine_width: float
    safe_margin: float

    @property
    def interior_size(self) -> tuple[float, float]:
        return self.interior_width, self.interior_height

    @property
    def cover_size(self) -> tuple[float, float]:
        return self.cover_width, self.cover_height

    @property
    def panel_width(self) -> float:
        return (self.cover_width - self.spine_width - 2 * self.cover_bleed) / 2

    @property
    def panel_height(self) -> float:
        return self.cover_height - 2 * self.cover_bleed

    @property
    def back_panel_x(self) -> float:
        return self.cover_bleed

    @property
    def spine_x(self) -> float:
        return self.cover_bleed + self.panel_width

    @property
    def front_panel_x(self) -> float:
        return self.spine_x + self.spine_width


def _inches(name: str, problems: list[str], *, low: float, high: float, allow_zero: bool = False) -> float:
    raw = _env(name)
    if not raw:
        problems.append(f"{name} is required")
        return 0.0
    try:
        value = float(raw)
    except ValueError:
        problems.append(f"{name} must be a number of inches")
        return 0.0
    if not math.isfinite(value) or value > high or value < low or (value == 0 and not allow_zero):
        problems.append(f"{name} must be between {low} and {high} inches")
        return 0.0
    return value


def load_product_spec() -> RpiProductSpec:
    """Read and validate the SKU template geometry. Raises RpiConfigError."""
    problems: list[str] = []
    sku = _env("RPI_PRINT_PRODUCT_SKU")
    if not sku:
        problems.append("RPI_PRINT_PRODUCT_SKU is required")

    raw_pages = _env("RPI_PRINT_SKU_PAGE_COUNT")
    page_count = 0
    if not raw_pages:
        problems.append("RPI_PRINT_SKU_PAGE_COUNT is required")
    else:
        try:
            page_count = int(raw_pages)
        except ValueError:
            problems.append("RPI_PRINT_SKU_PAGE_COUNT must be an integer")
        else:
            if page_count != STORYBOOK_PAGE_COUNT:
                problems.append(
                    f"RPI_PRINT_SKU_PAGE_COUNT must be {STORYBOOK_PAGE_COUNT} (the Storybook interior page count including the title and closing leaves); "
                    "configure a SKU/template generated for 20 interior pages"
                )

    interior_w = _inches("RPI_PRINT_INTERIOR_WIDTH_IN", problems, low=2, high=30)
    interior_h = _inches("RPI_PRINT_INTERIOR_HEIGHT_IN", problems, low=2, high=30)
    interior_bleed = _inches("RPI_PRINT_INTERIOR_BLEED_IN", problems, low=0, high=1.5, allow_zero=True)
    cover_w = _inches("RPI_PRINT_COVER_WIDTH_IN", problems, low=4, high=60)
    cover_h = _inches("RPI_PRINT_COVER_HEIGHT_IN", problems, low=2, high=30)
    cover_bleed = _inches("RPI_PRINT_COVER_BLEED_IN", problems, low=0, high=3, allow_zero=True)
    spine_w = _inches("RPI_PRINT_SPINE_WIDTH_IN", problems, low=0, high=3)
    safe_margin = DEFAULT_SAFE_MARGIN_IN
    if _env("RPI_PRINT_SAFE_MARGIN_IN"):
        safe_margin = _inches("RPI_PRINT_SAFE_MARGIN_IN", problems, low=0.125, high=2)

    if not problems:
        trim_w = interior_w - 2 * interior_bleed
        trim_h = interior_h - 2 * interior_bleed
        panel_w = (cover_w - spine_w - 2 * cover_bleed) / 2
        panel_h = cover_h - 2 * cover_bleed
        min_panel = 2 * safe_margin + 1
        if trim_w < min_panel or trim_h < min_panel:
            problems.append("interior page minus bleed leaves no usable safe area; check RPI_PRINT_INTERIOR_* values")
        if panel_w < min_panel or panel_h < min_panel:
            problems.append(
                "cover width/height minus spine and bleed leaves no usable front/back panel; check RPI_PRINT_COVER_* "
                "and RPI_PRINT_SPINE_WIDTH_IN values"
            )
        elif abs(panel_w - trim_w) > 1.0 or abs(panel_h - trim_h) > 1.0:
            problems.append(
                f"cover panel ({panel_w:.3f}in x {panel_h:.3f}in) does not match the interior trim "
                f"({trim_w:.3f}in x {trim_h:.3f}in); the cover and interior values must come from the same SKU template"
            )

    if problems:
        raise RpiConfigError(problems)

    return RpiProductSpec(
        sku=sku,
        page_count=page_count,
        interior_width=interior_w * POINTS_PER_INCH,
        interior_height=interior_h * POINTS_PER_INCH,
        interior_bleed=interior_bleed * POINTS_PER_INCH,
        cover_width=cover_w * POINTS_PER_INCH,
        cover_height=cover_h * POINTS_PER_INCH,
        cover_bleed=cover_bleed * POINTS_PER_INCH,
        spine_width=spine_w * POINTS_PER_INCH,
        safe_margin=safe_margin * POINTS_PER_INCH,
    )


def config_problems() -> list[str]:
    problems = [f"{name} is required" for name in CREDENTIAL_ENV_VARS if not _env(name)]
    try:
        load_product_spec()
    except RpiConfigError as exc:
        problems.extend(p for p in exc.problems if p not in problems)
    return problems


def webhook_url() -> str:
    """Per-order webhookUrl sent to RPI, carrying our shared token so callbacks can be authenticated."""
    url = _env("RPI_PRINT_WEBHOOK_URL")
    secret = _env("RPI_PRINT_WEBHOOK_SECRET")
    if not url or not secret:
        return ""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}token={quote(secret, safe='')}"


def _first(source: dict, *keys: str) -> Any:
    for key in keys:
        value = source.get(key)
        if value not in (None, ""):
            return value
    return None


def _strip_full_order_id(value: str) -> str:
    # fullOrderId is "<customer name>/<customerOrderId>".
    return value.rsplit("/", 1)[-1] if "/" in value else value


class RpiPrintService:
    def __init__(self):
        self.base_url = (_env("RPI_PRINT_API_BASE_URL") or DEFAULT_API_BASE_URL).rstrip("/")

    @staticmethod
    def authorization_header() -> str:
        key = _env("RPI_PRINT_API_KEY")
        secret = _env("RPI_PRINT_SHARED_SECRET")
        if not key or not secret:
            raise RuntimeError("RPI_PRINT_API_KEY and RPI_PRINT_SHARED_SECRET must both be configured")
        token = base64.b64encode(f"{key}:{secret}".encode()).decode()
        return f"Basic {token}"

    def _request(self, method: str, path: str, *, json: dict | None = None, retries: int = 1) -> dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {
            "Authorization": self.authorization_header(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                resp = requests.request(method, url, headers=headers, json=json, timeout=60)
            except requests.RequestException as exc:
                last_exc = exc
                logger.warning("rpi print %s %s attempt %s/%s failed: %s", method, path, attempt + 1, retries, exc)
                if attempt < retries - 1:
                    time.sleep(0.5 * (2 ** attempt))
                continue
            if resp.status_code >= 400:
                rejected = RpiPrintRejected(resp.status_code, f"RPI Print request failed ({resp.status_code}): {resp.text[:300]}")
                if rejected.definitive or attempt >= retries - 1:
                    raise rejected
                last_exc = rejected
                time.sleep(0.5 * (2 ** attempt))
                continue
            if not resp.content:
                return {}
            try:
                payload = resp.json()
            except ValueError:
                return {}
            return payload if isinstance(payload, dict) else {}
        raise RuntimeError(str(last_exc) if last_exc else "RPI Print request failed")

    def create_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        # Never auto-retry order creation: a timed-out request may already have been stored,
        # and resubmitting could print and ship a second paid copy.
        return self._request("POST", "/orders/create", json=payload, retries=1)

    def get_order(self, customer_order_id: str) -> dict[str, Any]:
        return self._request("GET", f"/orders/{quote(customer_order_id, safe='')}", retries=2)

    @staticmethod
    def parse_order_state(payload: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(payload, dict):
            return None
        source = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        if isinstance(source.get("order"), dict):
            source = source["order"]

        order_id = _first(source, "customerOrderId", "fullOrderId", "orderId", "id")
        status = str(_first(source, "status", "orderStatus") or "")
        message = str(_first(source, "message", "statusMessage", "error") or "")

        tracking: dict[str, Any] = {}
        shipments = source.get("shipments") if isinstance(source.get("shipments"), list) else []
        candidates = [source] + [s for s in shipments if isinstance(s, dict)]
        for candidate in candidates:
            for out_key, keys in (
                ("tracking_number", ("trackingNumber", "tracking_number")),
                ("tracking_url", ("trackingUrl", "tracking_url")),
                ("carrier", ("carrier", "shippingCarrier")),
            ):
                value = _first(candidate, *keys)
                if value and out_key not in tracking:
                    tracking[out_key] = value

        if not order_id and not status and not tracking and not message:
            return None
        return {
            "order_id": _strip_full_order_id(str(order_id or "")),
            "status": status.upper(),
            "message": message[:500],
            "tracking_info": tracking,
        }

    @classmethod
    def parse_webhook(cls, payload: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(payload, dict):
            return None
        snapshot = cls.parse_order_state(payload)
        if not snapshot:
            return None
        source = str(payload.get("source") or "")
        # "OrderStoring" callbacks mean the order was rejected before acceptance (deferred validation).
        if source == "OrderStoring" and not snapshot["status"]:
            snapshot["status"] = "FAILED"
        return {"source": source, **snapshot}


rpiprint_service = RpiPrintService()
