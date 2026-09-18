import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)


class ProdigiService:
    def __init__(self):
        self.auth_url = os.environ.get("PRODIGI_AUTH_URL", "https://api.prodigi.com/oauth/token")
        self.base_url = os.environ.get("PRODIGI_API_BASE_URL", "https://api.prodigi.com").rstrip("/")
        self.api_key = os.environ.get("PRODIGI_API_KEY", "")
        self._access_token = ""
        self._token_expires_at: datetime | None = None

    def _token_valid(self) -> bool:
        if not self._access_token or not self._token_expires_at:
            return False
        return datetime.now(timezone.utc) < self._token_expires_at

    def get_access_token(self, force_refresh: bool = False) -> str:
        if not force_refresh and self._token_valid():
            return self._access_token
        if not self.api_key:
            raise RuntimeError("PRODIGI_API_KEY is not configured")
        resp = requests.post(
            self.auth_url,
            data={"grant_type": "client_credentials"},
            auth=(self.api_key, ""),
            timeout=30,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Prodigi auth failed ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise RuntimeError("Prodigi auth response did not contain access_token")
        expires_in = int(data.get("expires_in") or 3600)
        self._access_token = token
        self._token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=max(30, expires_in - 60))
        return token

    def _request(self, method: str, path: str, *, json: dict | None = None, retries: int = 3) -> dict[str, Any]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_exc: Exception | None = None
        for attempt in range(retries):
            token = self.get_access_token(force_refresh=attempt > 0)
            try:
                auth_header = "Bearer " + token
                resp = requests.request(
                    method,
                    url,
                    headers={"Authorization": auth_header, "Content-Type": "application/json"},
                    json=json,
                    timeout=45,
                )
                if resp.status_code in (408, 429, 500, 502, 503, 504):
                    raise RuntimeError(f"retryable status {resp.status_code}: {resp.text[:200]}")
                if resp.status_code >= 400:
                    raise RuntimeError(f"Prodigi request failed ({resp.status_code}): {resp.text[:300]}")
                return resp.json() if resp.content else {}
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning("prodigi request attempt %s/%s failed: %s", attempt + 1, retries, exc)
                if attempt < retries - 1:
                    time.sleep(0.5 * (2 ** attempt))
        raise RuntimeError(str(last_exc) if last_exc else "Prodigi request failed")

    def create_print_job(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/print-jobs/", json=payload)

    def get_print_job(self, job_id: str) -> dict[str, Any]:
        return self._request("GET", f"/print-jobs/{job_id}/")

    def get_cover_dimensions(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/cover-dimensions/", json=payload)

    @staticmethod
    def parse_status_event(payload: dict[str, Any]) -> dict[str, Any] | None:
        event_type = payload.get("event_type") or payload.get("eventType") or payload.get("event")
        if event_type != "PRINT_JOB_STATUS_CHANGED":
            return None
        data = payload.get("data") or payload.get("print_job") or payload
        tracking = data.get("tracking") or data.get("tracking_info") or {}
        return {
            "event_type": event_type,
            "job_id": str(data.get("id") or data.get("print_job_id") or ""),
            "external_id": str(data.get("external_id") or ""),
            "status": str(data.get("status") or payload.get("status") or ""),
            "tracking_info": tracking if isinstance(tracking, dict) else {},
        }


prodigi_service = ProdigiService()
