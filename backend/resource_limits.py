"""Cross-process memory budgets, backed by expiring MongoDB leases."""
import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

logger = logging.getLogger(__name__)
LIMITS = {
    "generation": max(1, int(os.getenv("GENERATION_ACTIVE_LIMIT", "1"))),
    "admission": max(1, int(os.getenv("GENERATION_ACTIVE_LIMIT", "1"))) + max(0, int(os.getenv("GENERATION_QUEUE_LIMIT", "4"))),
    "review": max(1, int(os.getenv("REVIEW_ACTIVE_LIMIT", "2"))),
    "upload": max(1, int(os.getenv("UPLOAD_ACTIVE_LIMIT", "2"))),
    "pdf": max(1, int(os.getenv("PDF_ACTIVE_LIMIT", "1"))),
}
LEASE_SECONDS = max(60, int(os.getenv("RESOURCE_LEASE_SECONDS", "180")))


def expiry():
    return (datetime.now(timezone.utc) + timedelta(seconds=LEASE_SECONDS)).isoformat()


async def acquire(db, resource):
    now = datetime.now(timezone.utc).isoformat()
    for index in range(LIMITS[resource]):
        key = f"{resource}:{index}"
        try:
            await db.resource_slots.update_one({"_id": key}, {"$setOnInsert": {"until": ""}}, upsert=True)
        except DuplicateKeyError:
            pass
        token = uuid.uuid4().hex
        slot = await db.resource_slots.find_one_and_update(
            {"_id": key, "until": {"$lte": now}},
            {"$set": {"token": token, "until": expiry()}},
            return_document=ReturnDocument.AFTER,
        )
        if slot:
            return {"_id": key, "token": token}
    return None


async def release(db, lease):
    if lease:
        await db.resource_slots.update_one(lease, {"$set": {"until": "", "token": ""}})


async def renew(db, lease):
    result = await db.resource_slots.update_one(
        {**lease, "until": {"$gt": datetime.now(timezone.utc).isoformat()}},
        {"$set": {"until": expiry()}},
    )
    return bool(result.matched_count)


async def run_blocking(function, *args):
    """Do not release a memory lease while its non-cancellable thread is still running."""
    task = asyncio.create_task(asyncio.to_thread(function, *args))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if task.done() and not task.cancelled():
            task.exception()
        raise


async def heartbeat(db, leases, worker):
    try:
        while True:
            await asyncio.sleep(LEASE_SECONDS / 3)
            for lease in leases:
                if lease and not await renew(db, lease):
                    worker.cancel()
                    return
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.warning("resource lease renewal unavailable")
        worker.cancel()


@asynccontextmanager
async def budget(db, resource):
    lease = await acquire(db, resource)
    if not lease:
        raise HTTPException(429, "Server capacity is busy. Please retry shortly.", headers={"Retry-After": "20"})
    task = asyncio.create_task(heartbeat(db, [lease], asyncio.current_task()))
    try:
        yield lease
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await release(db, lease)


class BodyLimitMiddleware:
    """Count ASGI chunks before multipart/JSON parsing, including chunked requests."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        limit = 6 * 1024 * 1024 if scope["path"].rstrip("/") == "/api/photos" else 256 * 1024
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = limit + 1
        from starlette.responses import JSONResponse
        if declared > limit:
            return await JSONResponse({"detail": "Request body too large"}, 413)(scope, receive, send)
        consumed = 0
        started = False
        rejected = False
        rejection_sent = False

        async def bounded_receive():
            nonlocal consumed, rejected
            if rejected:
                # BaseHTTPMiddleware's disconnect listener may read again after FastAPI
                # handles the 413. Wait for its response task to cancel that listener;
                # neither drain the oversized body nor raise a second exception.
                await asyncio.Event().wait()
            message = await receive()
            consumed += len(message.get("body", b""))
            if consumed > limit:
                if started:
                    return {"type": "http.disconnect"}
                rejected = True
                raise HTTPException(413, "Request body too large")
            return message

        async def tracked_send(message):
            nonlocal started, rejection_sent
            if message["type"] == "http.response.start":
                if rejected:
                    message = {**message, "status": 413, "headers": [
                        (key, value) for key, value in message.get("headers", [])
                        if key.lower() not in (b"content-length", b"content-type")
                    ] + [(b"content-type", b"application/json")]}
                started = True
            elif rejected and message["type"] == "http.response.body":
                if rejection_sent:
                    return
                rejection_sent = True
                message = {"type": "http.response.body", "body": b'{"detail":"Request body too large"}', "more_body": False}
            await send(message)

        try:
            if scope["path"].rstrip("/") == "/api/photos" and scope["method"] == "POST":
                application = scope.get("app")
                if application and not getattr(application.state, "database_available", True):
                    return await JSONResponse({"detail": "Database is temporarily unavailable"}, 503)(scope, receive, send)
                from database import db
                # Admission precedes Starlette's multipart spool and endpoint dependencies.
                async with budget(db, "upload"):
                    scope["upload_budget"] = True
                    await self.app(scope, bounded_receive, tracked_send)
            else:
                await self.app(scope, bounded_receive, tracked_send)
        except HTTPException as exc:
            if started:
                raise
            await JSONResponse({"detail": exc.detail}, exc.status_code)(scope, receive, send)
