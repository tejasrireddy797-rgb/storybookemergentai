import asyncio
import base64
import io
import os
import uuid

from PIL import Image

from storage import APP_NAME, MAX_OBJECT_BYTES, get_object, put_object

PREFIX = "asset:"
MAX_IMAGE_PIXELS = max(1, int(os.getenv("MAX_IMAGE_PIXELS", "16000000")))


def checked_image(data):
    if len(data) > MAX_OBJECT_BYTES:
        raise ValueError("Image exceeds byte limit")
    image = Image.open(io.BytesIO(data))
    if image.width * image.height > MAX_IMAGE_PIXELS:
        image.close()
        raise ValueError("Image exceeds pixel limit")
    return image


def decode_image(value):
    if value.startswith(PREFIX):
        return get_object(value[len(PREFIX):])[0]
    if not value.startswith("data:image/") or "," not in value:
        return b""
    payload = value.split(",", 1)[1]
    if len(payload) > (MAX_OBJECT_BYTES * 4 // 3 + 4):
        raise ValueError("Image exceeds byte limit")
    return base64.b64decode(payload, validate=True)


async def persist_image(book_id, value, slot):
    if not value.startswith("data:image/"):
        return value
    raw = decode_image(value)
    # UUIDs isolate concurrent/recovered attempts; no public object URLs are emitted.
    path = f"{APP_NAME}/books/{book_id}/{slot}-{uuid.uuid4().hex}.jpg"
    from resource_limits import run_blocking
    await run_blocking(put_object, path, raw, "image/jpeg")
    return PREFIX + path


def asset_urls(book, prefix):
    result = dict(book)
    for field, slot in (("cover_image", "cover"), ("back_cover_image", "back-cover")):
        if str(result.get(field, "")).startswith((PREFIX, "data:image/")):
            result[field] = f"{prefix}/assets/{slot}"
    result["pages"] = [
        {**page, "image_base64": f"{prefix}/assets/{page.get('page_number', index)}"}
        if str(page.get("image_base64", "")).startswith((PREFIX, "data:image/")) else dict(page)
        for index, page in enumerate(result.get("pages", []), start=1)
    ]
    return result
