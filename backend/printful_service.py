import logging
import os
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)


class PrintfulRejected(RuntimeError):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(message)


class PrintfulService:
    def __init__(self):
        self.base_url = os.environ.get("PRINTFUL_API_BASE_URL", "https://api.printful.com").rstrip("/")

    def _request(self, method: str, path: str, *, json: dict | None = None, retries: int = 3) -> dict[str, Any]:
        token = (os.environ.get("PRINTFUL_API_KEY") or "").strip()
        if not token:
            raise RuntimeError("PRINTFUL_API_KEY is not configured")
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_exc: Exception | None = None
        for attempt in range(retries):
            try:
                resp = requests.request(
                    method,
                    url,
                    headers={
                        "Authorization": "Bearer " + token,
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    json=json,
                    timeout=45,
                )
                if resp.status_code in (408, 429, 500, 502, 503, 504):
                    raise RuntimeError(f"retryable status {resp.status_code}: {resp.text[:200]}")
                if resp.status_code >= 400:
                    raise PrintfulRejected(resp.status_code, f"Printful request failed ({resp.status_code}): {resp.text[:300]}")
                if not resp.content:
                    return {}
                payload = resp.json()
                if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
                    return payload["result"]
                return payload if isinstance(payload, dict) else {}
            except Exception as exc:  # noqa: BLE001
                if isinstance(exc, PrintfulRejected):
                    raise
                last_exc = exc
                logger.warning("printful request attempt %s/%s failed: %s", attempt + 1, retries, exc)
                if attempt < retries - 1:
                    time.sleep(0.5 * (2 ** attempt))
        raise RuntimeError(str(last_exc) if last_exc else "Printful request failed")

    def create_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/orders", json=payload)

    def get_order(self, order_id: str) -> dict[str, Any]:
        return self._request("GET", f"/orders/{order_id}")

    @staticmethod
    def _snapshot(payload: dict[str, Any]) -> dict[str, Any] | None:
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        if not data and isinstance(payload.get("result"), dict):
            data = payload["result"]
        source = data or payload
        order = source.get("order") if isinstance(source.get("order"), dict) else {}
        shipment = source.get("shipment") if isinstance(source.get("shipment"), dict) else {}
        shipments = source.get("shipments") if isinstance(source.get("shipments"), list) else []
        shipment = shipment or (shipments[0] if shipments and isinstance(shipments[0], dict) else {})
        tracking = (
            source.get("tracking")
            if isinstance(source.get("tracking"), dict)
            else source.get("tracking_info")
            if isinstance(source.get("tracking_info"), dict)
            else shipment.get("tracking")
            if isinstance(shipment.get("tracking"), dict)
            else {}
        )
        if not tracking and shipment:
            tracking = {
                key: value
                for key, value in {
                    "tracking_number": shipment.get("tracking_number"),
                    "tracking_url": shipment.get("tracking_url"),
                    "carrier": shipment.get("carrier"),
                    "status": shipment.get("status"),
                }.items()
                if value
            }

        order_id = (
            order.get("id")
            or source.get("id")
            or shipment.get("order_id")
            or payload.get("id")
            or payload.get("order_id")
        )
        external_id = (
            order.get("external_id")
            or source.get("external_id")
            or payload.get("external_id")
        )
        status = (
            order.get("status")
            or shipment.get("status")
            or source.get("status")
            or payload.get("status")
            or ""
        )

        if not order_id and not external_id and not status and not tracking:
            return None

        return {
            "order_id": str(order_id or ""),
            "external_id": str(external_id or ""),
            "status": str(status or ""),
            "tracking_info": tracking if isinstance(tracking, dict) else {},
        }

    @classmethod
    def parse_order_state(cls, payload: dict[str, Any]) -> dict[str, Any] | None:
        return cls._snapshot(payload)

    @classmethod
    def parse_status_event(cls, payload: dict[str, Any]) -> dict[str, Any] | None:
        event_type = payload.get("type") or payload.get("event") or payload.get("event_type") or payload.get("eventType")
        normalized = str(event_type or "").strip().lower().replace(":", "_")
        if not normalized:
            return None
        supported_events = {
            "order_created",
            "order_updated",
            "order_failed",
            "order_canceled",
            "order_put_hold",
            "order_remove_hold",
            "order_confirmed",
            "order_fulfilled",
            "package_shipped",
            "shipment_sent",
            "shipment_tracking_updated",
            "shipment_delivered",
        }
        if normalized not in supported_events:
            return None
        snapshot = cls._snapshot(payload)
        if not snapshot:
            return None
        return {
            "event_type": normalized,
            **snapshot,
        }


printful_service = PrintfulService()
