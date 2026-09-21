import asyncio
import base64
import io
import ipaddress
import json
import logging
import os
import socket
from urllib.parse import urlparse

from PIL import Image
import requests

from models import CreateStoryInput

IMAGE_CONCURRENCY = asyncio.Semaphore(6)
RETRY_EMPHASIS = (
    "IMPORTANT: the previous attempt contained inappropriate elements. Render a plain unmarked forehead, "
    "no religious symbols other than Christian ones, no text, fully modest and gentle."
)
REVIEW_PROMPT = (
    "You are a content reviewer for a Christian children's storybook publisher. Examine this illustration and "
    "answer ONLY with minified JSON {\"ok\": true|false, \"issues\": [\"...\"]}. Set ok=false if ANY of these appear: "
    "a bindi, tilak, kumkum, sindoor or any dot/mark on a forehead; symbols, idols, deities, garments or gestures "
    "specific to non-Christian religions (Hindu, Buddhist, Islamic, occult, zodiac, new-age); visible text or "
    "letters; immodest clothing, nudity, violence, gore, horror, weapons, alcohol, or anything frightening for a "
    "child. Describe each issue in a few words. Otherwise ok=true with an empty issues list."
)
CHRISTIAN_VISUAL_RULES = (
    "This is a Christian storybook: characters must have plain, unmarked foreheads — strictly NO bindi, tilak, "
    "kumkum, sindoor, or any forehead dot or mark. Do NOT include symbols, garments, idols, or imagery from other "
    "religions (no Hindu, Buddhist, Islamic, or occult symbols, no statues of deities, no zodiac). Christian imagery "
    "such as a simple cross, church, open Bible, praying hands, dove, or candlelight is welcome when it fits the scene. "
    "Clothing is modest, everyday, Western or culturally neutral."
)
OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_TEXT_MODEL = os.environ.get("OPENAI_TEXT_MODEL", "gpt-4o")
OPENAI_IMAGE_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "dall-e-3")
logger = logging.getLogger(__name__)


def _openai_client():
    from openai import AsyncOpenAI
    return AsyncOpenAI(api_key=OPENAI_KEY, timeout=180.0, max_retries=1)


def _compress(mime: str, b64: str) -> str:
    try:
        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
        img.thumbnail((1024, 1024))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=86, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return f"data:{mime};base64,{b64}"

CONTENT_POLICY = (
    "You are a Christian faith-based personalized storybook generator. "
    "You create ONLY wholesome, uplifting, family-friendly stories that celebrate Christian "
    "values such as love, kindness, forgiveness, hope, gratitude, prayer, family, and faith in God. "
    "The audience is adults creating personalized gifts for families and believers. "
    "NEVER produce vulgar, sexually explicit, pornographic, hateful, graphically violent, or otherwise "
    "inappropriate content, and never content that exploits or sexualizes children. "
    "Respect the customer's selected Christian tradition and be theologically gentle and inclusive. "
    "You MUST NOT invent or fabricate Bible quotations, chapter, or verse numbers. "
    "Only include an exact Bible verse if the customer supplied one; otherwise refer to scripture "
    "in a general, paraphrased way without quoting a specific verse. "
    "If a request violates these rules, politely refuse and offer a wholesome alternative."
)


class RefusalError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _build_prompt(data: CreateStoryInput) -> str:
    verse_block = "No Bible verse supplied. Do NOT quote any specific verse."
    if data.bible_verse.strip():
        verse_block = (
            f'The customer supplied this EXACT verse text to use verbatim (do not alter it): '
            f'"{data.bible_verse.strip()}"'
            + (f' — Reference: {data.bible_reference.strip()}' if data.bible_reference.strip() else "")
        )
    values = ", ".join(data.values) if data.values else "love, faith, and gratitude"
    prayer_block = "No custom prayer requested; leave \"custom_prayer\" as an empty string."
    if data.custom_prayer_request.strip():
        prayer_block = (
            "The customer requested a personalized prayer/message page based on these words: "
            f'"{data.custom_prayer_request.strip()}". Write a warm 4-7 sentence prayer or message '
            f"addressed to {data.recipient_name} in \"custom_prayer\" (no invented scripture quotes)."
        )
    return f"""Create a personalized Christian storybook as a JSON object.

Recipient name: {data.recipient_name}
Relationship to recipient: {data.relationship or "not specified"}
Occasion: {data.occasion}
Christian tradition: {data.tradition}
Christian values / themes to celebrate: {values}
Tone: {data.tone}
Extra personal details: {data.details or "none"}
People shown in the customer's reference photos: {data.photo_notes or "none provided"}
Number of story pages: EXACTLY {data.page_count} — the "pages" array MUST contain exactly {data.page_count} items, no more and no fewer (the cover, dedication, and closing blessing are separate and do not count as pages).
Bible verse rule: {verse_block}
Custom prayer rule: {prayer_block}

Return ONLY valid minified JSON (no markdown fences) with exactly this schema:
{{
  "allowed": true,
  "refusal_message": "",
  "title": "short evocative storybook title",
  "subtitle": "a gentle one-line subtitle",
  "dedication": "1-2 sentence dedication addressed to {data.recipient_name}",
  "cover_illustration_prompt": "vivid visual description for the cover art, no text in image; describe only Christian or neutral imagery (never bindis, tilaks, or symbols of other religions)",
  "pages": [
    {{"text": "2-4 warm sentences of story for this page", "illustration_prompt": "vivid visual scene description, no text/words in the image, Christian or neutral imagery only (no bindi/tilak or other religions' symbols)"}}
  ],
  "custom_prayer": "",
  "closing_blessing": "a short closing blessing or prayer (do NOT quote a specific verse unless the customer supplied one)"
}}

Rules:
- "pages" MUST contain exactly {data.page_count} items.
- The story must be a single flowing narrative celebrating the chosen values and occasion, personalized with the recipient's name.
- Keep language wholesome and age-inclusive.
- If (and ONLY if) the request violates the content policy, set "allowed" to false, put a kind refusal plus a wholesome alternative suggestion in "refusal_message", and leave the other fields empty."""


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1:
            return json.loads(text[start : end + 1])
        raise


async def _openai_story_json(data: CreateStoryInput) -> dict:
    r = await _openai_client().chat.completions.create(
        model=OPENAI_TEXT_MODEL,
        messages=[{"role": "system", "content": CONTENT_POLICY}, {"role": "user", "content": _build_prompt(data)}],
        response_format={"type": "json_object"},
    )
    return _parse_json(r.choices[0].message.content or "{}")


async def _openai_image(full_prompt: str, refs: list[str] | None) -> str:
    client = _openai_client()
    async with IMAGE_CONCURRENCY:
        # DALL-E 3 does not support image editing with references
        # Using generation only for now
        params = {
            "model": OPENAI_IMAGE_MODEL,
            "prompt": full_prompt,
            "quality": "standard",
            "size": "1024x1024",
            "n": 1,
        }
        try:
            res = await client.images.generate(**params, response_format="b64_json")
        except Exception as exc:  # noqa: BLE001
            if not _should_retry_image_without_b64(exc):
                raise
            logger.warning(
                "[image_gen] image API rejected response_format; retrying without it model=%s error_type=%s status=%s code=%s",
                OPENAI_IMAGE_MODEL,
                type(exc).__name__,
                getattr(exc, "status_code", None),
                getattr(exc, "code", None),
            )
            res = await client.images.generate(**params)
    item = res.data[0] if getattr(res, "data", None) else None
    b64_json = _image_response_field(item, "b64_json")
    if b64_json:
        return _compress(_mime_from_base64_image(b64_json), b64_json)
    url = _image_response_field(item, "url")
    if url:
        return await _fetch_image_data_url(url)
    logger.warning(
        "[image_gen] image API returned no usable image data model=%s has_data=%s response_item_fields=%s",
        OPENAI_IMAGE_MODEL,
        bool(getattr(res, "data", None)),
        _image_response_present_fields(item),
    )
    return ""


def _image_response_field(item, field: str) -> str:
    if not item:
        return ""
    if isinstance(item, dict):
        return item.get(field, "") or ""
    return getattr(item, field, "") or ""


def _should_retry_image_without_b64(exc: Exception) -> bool:
    message = str(exc).lower()
    return "response_format" in message and any(
        term in message for term in ("unsupported", "unknown", "invalid", "extra inputs", "unexpected keyword")
    )


async def _fetch_image_data_url(url: str) -> str:
    await _validate_remote_image_url(url)
    response = await asyncio.to_thread(requests.get, url, timeout=60, allow_redirects=False, stream=True)
    try:
        response.raise_for_status()
        await asyncio.to_thread(_assert_response_peer_is_public, response)
        mime = (response.headers.get("content-type") or "").split(";", 1)[0].strip() or _mime_from_url(url)
        content = await asyncio.to_thread(lambda: response.content)
    finally:
        try:
            response.close()
        except Exception:  # noqa: BLE001
            pass
    return _compress(mime, base64.b64encode(content).decode())


async def _validate_remote_image_url(url: str) -> None:
    await asyncio.to_thread(_validate_remote_image_url_sync, url)


def _validate_remote_image_url_sync(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("image url must be http(s)")
    host = parsed.hostname.strip().lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("image url host is not allowed")
    _assert_public_ip(host)


def _assert_public_ip(host: str) -> None:
    try:
        ip = ipaddress.ip_address(host)
        ips = [ip]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None, family=socket.AF_UNSPEC, proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            raise ValueError("image url host did not resolve") from exc
        ips = []
        for family, _socktype, _proto, _canonname, sockaddr in infos:
            if family == socket.AF_INET:
                ips.append(ipaddress.ip_address(sockaddr[0]))
            elif family == socket.AF_INET6:
                ips.append(ipaddress.ip_address(sockaddr[0]))
        if not ips:
            raise ValueError("image url host did not resolve to IP addresses")
    for ip in ips:
        if not ip.is_global:
            raise ValueError("image url resolved to a non-public address")


def _assert_response_peer_is_public(response) -> None:
    peer_ip = _response_peer_ip(response)
    if peer_ip and not ipaddress.ip_address(peer_ip).is_global:
        raise ValueError("image response connected to a non-public address")


def _response_peer_ip(response) -> str | None:
    raw = getattr(response, "raw", None)
    sockets = [
        getattr(getattr(raw, "_connection", None), "sock", None),
        getattr(getattr(raw, "connection", None), "sock", None),
        getattr(getattr(getattr(getattr(raw, "_original_response", None), "fp", None), "raw", None), "_sock", None),
    ]
    for sock in sockets:
        if sock and hasattr(sock, "getpeername"):
            peer = sock.getpeername()
            if isinstance(peer, tuple) and peer:
                return peer[0]
    return None


def _image_response_present_fields(item) -> list[str]:
    return [field for field in ("b64_json", "url", "revised_prompt") if _image_response_field(item, field)]


def _mime_from_base64_image(b64: str) -> str:
    try:
        img = Image.open(io.BytesIO(base64.b64decode(b64)))
        return Image.MIME.get(img.format or "", "image/jpeg")
    except Exception:  # noqa: BLE001
        return "image/jpeg"


def _mime_from_url(url: str) -> str:
    path = urlparse(url).path.lower()
    if path.endswith(".png"):
        return "image/png"
    if path.endswith(".webp"):
        return "image/webp"
    return "image/jpeg"


async def review_image(data_url: str) -> dict:
    if not data_url:
        return {"ok": True, "issues": []}
    try:
        r = await _openai_client().chat.completions.create(
            model=OPENAI_TEXT_MODEL,
            messages=[{"role": "user", "content": [
                {"type": "text", "text": REVIEW_PROMPT},
                {"type": "image_url", "image_url": {"url": data_url, "detail": "low"}},
            ]}],
            response_format={"type": "json_object"},
        )
        out = _parse_json(r.choices[0].message.content or "{}")
        return {"ok": bool(out.get("ok", True)), "issues": [str(i) for i in out.get("issues", [])][:6]}
    except Exception as exc:  # noqa: BLE001
        print(f"[review] openai failed: {str(exc)[:120]}")
        return {"ok": True, "issues": [], "error": "review unavailable"}


async def regenerate_page_image(book: dict, page_index: int, refs: list[str] | None = None) -> tuple[str, dict]:
    """page_index 0 = cover, 1..N = story pages. Returns (image, review)."""
    prompt = book.get("cover_prompt", book.get("title", "")) if page_index == 0 else book["pages"][page_index - 1].get("illustration_prompt", "")
    img = await _generate_image(prompt + " " + RETRY_EMPHASIS, book.get("art_style") or "Soft Watercolor", refs, book.get("photo_notes", ""))
    rev = await review_image(img) if img else {"ok": False, "issues": ["generation failed"]}
    return img, rev


async def _generate_story_json(data: CreateStoryInput) -> dict:
    return await _openai_story_json(data)


async def _generate_image(prompt: str, art_style: str, refs: list[str] | None = None, photo_notes: str = "") -> str:
    full_prompt = (
        f"{art_style} children's storybook illustration. {prompt}. "
        "Warm, wholesome, reverent Christian family art, soft natural lighting, "
        "gentle earthy palette. Absolutely no text, letters, or words in the image. "
        + CHRISTIAN_VISUAL_RULES
    )
    if refs:
        full_prompt += (
            " The reference photos show the real people this story is about"
            + (f" ({photo_notes.strip()})" if photo_notes.strip() else "")
            + ". Keep their likeness recognizable (face shape, hair, skin tone, age) while rendering them in the illustration style. "
            "Depict them modestly and respectfully. Do not add any forehead marks, dots, or jewelry that are not in the reference photo; "
            "the forehead must be plain and unmarked."
        )
    try:
        return await _openai_image(full_prompt, refs)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "[image_gen] openai failed model=%s error_type=%s status=%s code=%s param=%s",
            OPENAI_IMAGE_MODEL,
            type(exc).__name__,
            getattr(exc, "status_code", None),
            getattr(exc, "code", None),
            getattr(exc, "param", None),
        )
    return ""


async def generate_storybook(data: CreateStoryInput, refs: list[str] | None = None) -> dict:
    story = await _generate_story_json(data)

    if not story.get("allowed", True):
        raise RefusalError(
            story.get("refusal_message")
            or "This request can't be fulfilled. Try a wholesome, uplifting theme instead."
        )

    pages = story.get("pages", [])[: data.page_count]
    art_style = data.art_style or "Soft Watercolor"

    image_tasks = [_generate_image(story.get("cover_illustration_prompt", story.get("title", "")), art_style, refs, data.photo_notes)]
    for p in pages:
        image_tasks.append(_generate_image(p.get("illustration_prompt", ""), art_style, refs, data.photo_notes))

    images = list(await asyncio.gather(*image_tasks))
    prompts = [story.get("cover_illustration_prompt", story.get("title", ""))] + [p.get("illustration_prompt", "") for p in pages]

    # Safety review: flag non-Christian symbols etc.; regenerate once, re-check, flag for admin if still off.
    review_flags = []
    reviews = await asyncio.gather(*[review_image(img) for img in images])
    for idx, (img, rev) in enumerate(zip(images, reviews)):
        if not img or rev.get("ok", True):
            continue
        retry = await _generate_image(prompts[idx] + " " + RETRY_EMPHASIS, art_style, refs, data.photo_notes)
        retry_rev = await review_image(retry) if retry else {"ok": False, "issues": rev.get("issues", [])}
        if retry and retry_rev.get("ok", True):
            images[idx] = retry
            review_flags.append({"page": idx, "issues": rev.get("issues", []), "regenerated": True, "resolved": True})
        else:
            if retry:
                images[idx] = retry
            review_flags.append({"page": idx, "issues": (retry_rev.get("issues") or rev.get("issues", [])), "regenerated": bool(retry), "resolved": False})

    cover_image = images[0]
    page_images = images[1:]

    built_pages = []
    for idx, p in enumerate(pages):
        built_pages.append({
            "page_number": idx + 1,
            "text": p.get("text", ""),
            "illustration_prompt": p.get("illustration_prompt", ""),
            "image_base64": page_images[idx] if idx < len(page_images) else "",
        })

    return {
        "title": story.get("title", f"A Story for {data.recipient_name}"),
        "subtitle": story.get("subtitle", ""),
        "dedication": story.get("dedication", ""),
        "cover_image": cover_image,
        "cover_prompt": prompts[0],
        "pages": built_pages,
        "custom_prayer": story.get("custom_prayer", "") if data.custom_prayer_request.strip() else "",
        "closing_blessing": story.get("closing_blessing", ""),
        "review_flags": review_flags,
        "needs_review": any(not f["resolved"] for f in review_flags),
    }
