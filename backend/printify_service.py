import logging
import os
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)


class PrintifyService:
    def __init__(self):
        self.base_url = os.environ.get("PRINTIFY_API_BASE_URL", "https://api.printify.com/v1").rstrip("/")

    def _request(self, method: str, path: str, *, json: dict | None = None, retries: int = 3) -> dict[str, Any]:
        token = (os.environ.get("PRINTIFY_API_TOKEN") or "").strip()
        if not token:
            raise RuntimeError("PRINTIFY_API_TOKEN is not configured")
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                resp = requests.request(
                    method,
                    url,
                    headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                    json=json,
                    timeout=45,
                )
                if resp.status_code in (408, 429, 500, 502, 503, 504):
                    raise RuntimeError(f"retryable status {resp.status_code}: {resp.text[:200]}")
                if resp.status_code >= 400:
                    raise RuntimeError(f"Printify request failed ({resp.status_code}): {resp.text[:300]}")
                return resp.json() if resp.content else {}
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning("printify request attempt %s/%s failed: %s", attempt + 1, retries, exc)
                if attempt < retries - 1:
                    time.sleep(0.5 * (2 ** attempt))
        raise RuntimeError(str(last_exc) if last_exc else "Printify request failed")

    def create_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        shop_id = (os.environ.get("PRINTIFY_SHOP_ID") or "").strip()
        if not shop_id:
            raise RuntimeError("PRINTIFY_SHOP_ID is not configured")
        return self._request("POST", f"/shops/{shop_id}/orders.json", json=payload)

    def get_order(self, order_id: str) -> dict[str, Any]:
        shop_id = (os.environ.get("PRINTIFY_SHOP_ID") or "").strip()
        if not shop_id:
            raise RuntimeError("PRINTIFY_SHOP_ID is not configured")
        return self._request("GET", f"/shops/{shop_id}/orders/{order_id}.json")

    @staticmethod
    def parse_status_event(payload: dict[str, Any]) -> dict[str, Any] | None:
        event_type = payload.get("type") or payload.get("event") or payload.get("event_type") or payload.get("eventType")
        if event_type not in {"order:created", "order:updated", "ORDER_UPDATED", "ORDER_CREATED"}:
            return None
        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        tracking = (
            data.get("tracking")
            or data.get("tracking_info")
            or data.get("shipment")
            or (data.get("shipments") or [{}])[0]
            or {}
        )
        resource = payload.get("resource") if isinstance(payload.get("resource"), dict) else {}
        order_id = (
            data.get("id")
            or data.get("order_id")
            or resource.get("id")
            or payload.get("id")
            or payload.get("order_id")
        )
        return {
            "event_type": event_type,
            "order_id": str(order_id or ""),
            "external_id": str(data.get("external_id") or payload.get("external_id") or ""),
            "status": str(data.get("status") or data.get("current_status") or payload.get("status") or payload.get("current_status") or ""),
            "tracking_info": tracking if isinstance(tracking, dict) else {},
        }


printify_service = PrintifyService()
