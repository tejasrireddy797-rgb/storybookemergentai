import logging
import os

import requests

logger = logging.getLogger(__name__)

STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
APP_NAME = "living-pages"
storage_key = None
MAX_OBJECT_BYTES = max(1024, int(os.environ.get("MAX_OBJECT_BYTES", str(20 * 1024 * 1024))))


def read_capped_response(resp, max_bytes=MAX_OBJECT_BYTES) -> bytes:
    try:
        resp.raise_for_status()
        if int(resp.headers.get("Content-Length", "0")) > max_bytes:
            raise ValueError("Object exceeds byte limit")
        data = bytearray()
        for chunk in resp.iter_content(64 * 1024):
            if len(data) + len(chunk) > max_bytes:
                raise ValueError("Object exceeds byte limit")
            data.extend(chunk)
        return bytes(data)
    finally:
        resp.close()


def fetch_image(url: str) -> tuple[bytes, str]:
    resp = requests.get(url, timeout=60, stream=True)
    ctype = resp.headers.get("content-type", "image/jpeg").split(";", 1)[0]
    if not ctype.startswith("image/"):
        resp.close()
        raise ValueError("Non-image response")
    return read_capped_response(resp), ctype


def init_storage(force: bool = False):
    global storage_key
    if storage_key and not force:
        return storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    storage_key = resp.json()["storage_key"]
    return storage_key


def _headers(content_type: str | None = None) -> dict:
    h = {"X-Storage-Key": init_storage()}
    if content_type:
        h["Content-Type"] = content_type
    return h


def put_object(path: str, data: bytes, content_type: str) -> dict:
    size = os.fstat(data.fileno()).st_size if hasattr(data, "fileno") else len(data)
    if size > MAX_OBJECT_BYTES:
        raise ValueError("Object exceeds byte limit")
    resp = requests.put(f"{STORAGE_URL}/objects/{path}", headers=_headers(content_type), data=data, timeout=120)
    if resp.status_code == 404:
        if hasattr(data, "seek"):
            data.seek(0)
        init_storage(force=True)
        resp = requests.put(f"{STORAGE_URL}/objects/{path}", headers=_headers(content_type), data=data, timeout=120)
    resp.raise_for_status()
    return resp.json()


def put_file_object(path, filename, content_type):
    with open(filename, "rb") as source:
        return put_object(path, source, content_type)


def get_object(path: str) -> tuple[bytes, str]:
    resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers=_headers(), timeout=60, stream=True)
    if resp.status_code == 404:
        resp.close()
        init_storage(force=True)
        resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers=_headers(), timeout=60, stream=True)
    ctype = resp.headers.get("Content-Type", "application/octet-stream")
    return read_capped_response(resp), ctype


def scrub_object(path: str) -> None:
    """Storage has no delete API: overwrite with zero bytes so the photo is gone."""
    try:
        put_object(path, b"", "application/octet-stream")
    except Exception:  # noqa: BLE001
        logger.warning("storage scrub unavailable")
