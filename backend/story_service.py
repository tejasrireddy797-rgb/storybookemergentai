import asyncio
import base64
import io
import json
import logging
import os
import re
from typing import Awaitable, Callable
import requests

from PIL import Image
import requests

from models import CreateStoryInput
from image_assets import checked_image
from storage import MAX_OBJECT_BYTES, fetch_image

IMAGE_BATCH_SIZE = max(1, min(4, int(os.getenv("IMAGE_BATCH_SIZE", "1"))))
IMAGE_CONCURRENCY = asyncio.Semaphore(IMAGE_BATCH_SIZE)
REVIEW_CONCURRENCY = asyncio.Semaphore(max(1, int(os.getenv("REVIEW_ACTIVE_LIMIT", "2"))))
_shared_client = None
_review_database = None
logger = logging.getLogger(__name__)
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
OPENAI_IMAGE_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-1")
MIN_PAGE_WORDS = 40
MAX_PAGE_WORDS = 50


def _openai_client():
    global _shared_client
    from openai import AsyncOpenAI
    if _shared_client is None:
        _shared_client = AsyncOpenAI(api_key=OPENAI_KEY, timeout=180.0, max_retries=1)
    return _shared_client


async def close_openai_client():
    global _shared_client
    if _shared_client is not None:
        await _shared_client.close()
        _shared_client = None


def _compress(mime: str, b64: str) -> str:
    try:
        if len(b64) > MAX_OBJECT_BYTES * 4 // 3 + 4:
            raise ValueError("Image exceeds byte limit")
        with checked_image(base64.b64decode(b64, validate=True)) as source:
            source.thumbnail((1024, 1024))
            with source.convert("RGB") as img:
                out = io.BytesIO()
                img.save(out, format="JPEG", quality=86, optimize=True)
                return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return ""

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


def _meta_value(entry: object, key: str) -> str:
    if isinstance(entry, dict):
        return str(entry.get(key) or "").strip()
    return str(getattr(entry, key, "") or "").strip()


def _reference_identity_mapping(photo_metadata: list[object] | None, photo_notes: str, refs_count: int) -> str:
    lines: list[str] = []
    metadata = photo_metadata or []
    for idx in range(refs_count):
        entry = metadata[idx] if idx < len(metadata) else None
        name = _meta_value(entry, "person_name") if entry else ""
        role = _meta_value(entry, "role") if entry else ""
        description = _meta_value(entry, "description") if entry else ""
        if not (name or role or description):
            continue
        line = f"Image {idx + 1}: {name or 'unnamed person'}"
        if role:
            line += f" — {role}"
        if description:
            line += f". {description}"
        if line[-1] not in ".!?":
            line += "."
        lines.append(line)

    notes = (photo_notes or "").strip()
    if lines:
        mapping = " ".join(lines)
        if notes:
            mapping += f" Additional photo notes: {notes}"
            if mapping[-1] not in ".!?":
                mapping += "."
        return mapping
    return notes or "none provided"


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
People shown in the customer's reference photos: {_reference_identity_mapping(data.photo_metadata, data.photo_notes, len(data.photo_ids))}
Number of story pages: EXACTLY {data.page_count} — the "pages" array MUST contain exactly {data.page_count} items, no more and no fewer (the cover, dedication, and closing blessing are separate and do not count as pages).
Bible verse rule: {verse_block}
Custom prayer rule: {prayer_block}

Return ONLY valid minified JSON (no markdown fences) with exactly this schema:
{{
  "allowed": true,
  "refusal_message": "",
  "title": "short evocative storybook title",
  "subtitle": "a gentle one-line subtitle",
  "dedication": "1-2 sentence dedication addressed to {data.recipient_name}, at most 300 characters",
  "cover_illustration_prompt": "vivid visual description for the cover art, no text in image; describe only Christian or neutral imagery (never bindis, tilaks, or symbols of other religions)",
  "pages": [
    {{"text": "one complete, coherent story paragraph of about 40-50 words with concrete details and emotional progression that fits on one page without overflow or scrolling", "illustration_prompt": "vivid visual scene description based on that final page text, no text/words in the image, Christian or neutral imagery only (no bindi/tilak or other religions' symbols)"}}
  ],
  "custom_prayer": "",
  "closing_blessing": "a short closing blessing or prayer, at most 300 characters (do NOT quote a specific verse unless the customer supplied one)"
}}

Rules:
- "pages" MUST contain exactly {data.page_count} items.
- The story must be a single flowing narrative celebrating the chosen values and occasion, personalized with the recipient's name.
- Each page text must be substantial: a coherent paragraph around 40-50 words that fits a single illustrated page without scrolling or overflow, not a short fragment.
- Each page's illustration prompt must match that page's final paragraph content.
- Dedication and closing blessing must each be at most 300 characters, including spaces.
- The full story arc should progress naturally from page 1 to page {data.page_count}.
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
    req = {
        "model": OPENAI_IMAGE_MODEL,
        "prompt": full_prompt,
        "quality": "auto",
        "size": "1024x1024",
        "n": 1,
    }

    def _decoded_reference_files() -> list[io.BytesIO]:
        decoded: list[io.BytesIO] = []
        for idx, ref in enumerate(refs or [], start=1):
            try:
                if len(ref) > MAX_OBJECT_BYTES * 4 // 3 + 4:
                    raise ValueError("Reference exceeds byte limit")
                payload = base64.b64decode(ref, validate=True)
            except Exception:  # noqa: BLE001
                logger.warning("[image_gen] skipped invalid reference image payload at index %s", idx)
                continue
            if not payload:
                logger.warning("[image_gen] skipped empty reference image payload at index %s", idx)
                continue
            file_obj = io.BytesIO(payload)
            file_obj.name = f"reference-{idx}.png"
            decoded.append(file_obj)
        return decoded

    async with IMAGE_CONCURRENCY:
        if refs:
            reference_files = _decoded_reference_files()
            if reference_files:
                edit_req = {**req, "quality": "high"}
                try:
                    res = await client.images.edit(
                        **edit_req,
                        image=reference_files,
                        input_fidelity="high",
                        response_format="b64_json",
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning("[image_gen] b64 edit request failed for model %s: %s", OPENAI_IMAGE_MODEL, type(exc).__name__)
                    try:
                        res = await client.images.edit(
                            **edit_req,
                            image=reference_files,
                            input_fidelity="high",
                        )
                    except Exception as retry_exc:  # noqa: BLE001
                        logger.warning("[image_gen] openai image edit failed for model %s: %s", OPENAI_IMAGE_MODEL, type(retry_exc).__name__)
                        return ""
            else:
                logger.warning("[image_gen] no usable reference image payloads; falling back to text-only image generation")
                try:
                    res = await client.images.generate(**req, response_format="b64_json")
                except Exception as exc:  # noqa: BLE001
                    logger.warning("[image_gen] b64 response request failed for model %s: %s", OPENAI_IMAGE_MODEL, type(exc).__name__)
                    try:
                        res = await client.images.generate(**req)
                    except Exception as retry_exc:  # noqa: BLE001
                        logger.warning("[image_gen] openai image generation failed for model %s: %s", OPENAI_IMAGE_MODEL, type(retry_exc).__name__)
                        return ""
        else:
            try:
                res = await client.images.generate(**req, response_format="b64_json")
            except Exception as exc:  # noqa: BLE001
                logger.warning("[image_gen] b64 response request failed for model %s: %s", OPENAI_IMAGE_MODEL, type(exc).__name__)
                try:
                    res = await client.images.generate(**req)
                except Exception as retry_exc:  # noqa: BLE001
                    logger.warning("[image_gen] openai image generation failed for model %s: %s", OPENAI_IMAGE_MODEL, type(retry_exc).__name__)
                    return ""
    items = getattr(res, "data", None) or []
    if not items:
        logger.warning("[image_gen] openai returned no image data for model %s", OPENAI_IMAGE_MODEL)
        return ""

    item = items[0]
    b64_json = item.get("b64_json") if isinstance(item, dict) else getattr(item, "b64_json", None)
    if b64_json:
        try:
            if len(b64_json) > MAX_OBJECT_BYTES * 4 // 3 + 4:
                raise ValueError("Image exceeds byte limit")
            base64.b64decode(b64_json, validate=True)
            return _compress("image/jpeg", b64_json)
        except Exception:  # noqa: BLE001
            logger.warning("[image_gen] invalid base64 image payload from openai for model %s", OPENAI_IMAGE_MODEL)

    image_url = item.get("url") if isinstance(item, dict) else getattr(item, "url", None)
    if image_url:
        if not str(image_url).startswith(("https://", "http://")):
            logger.warning("[image_gen] rejected non-http image url payload")
            return ""
        try:
            payload, mime = await asyncio.to_thread(fetch_image, image_url)
            return await asyncio.to_thread(_compress, mime, base64.b64encode(payload).decode())
        except Exception as exc:  # noqa: BLE001
            logger.warning("[image_gen] failed to fetch openai image url: %s", type(exc).__name__)
            return ""

    logger.warning("[image_gen] openai returned unusable image payload for model %s", OPENAI_IMAGE_MODEL)
    return ""


def _count_words(text: str) -> int:
    return len([w for w in text.split() if w.strip(".,!?;:")])


def _bounded_edit_text(value: object) -> str:
    cleaned = " ".join(str(value or "").split())
    if len(cleaned) <= 300:
        return cleaned
    bounded = cleaned[:300]
    if not cleaned[300].isspace() and not bounded[-1].isspace() and " " in bounded:
        bounded = bounded.rsplit(" ", 1)[0]
    return bounded.rstrip()


def _fit_page_text(text: str) -> str:
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return ""

    if _count_words(cleaned) <= MAX_PAGE_WORDS:
        return cleaned

    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", cleaned)
        if sentence.strip()
    ]
    fitted: list[str] = []
    for sentence in sentences:
        candidate = " ".join(fitted + [sentence]).strip()
        if _count_words(candidate) > MAX_PAGE_WORDS:
            break
        fitted.append(sentence)

    if fitted and _count_words(" ".join(fitted)) >= MIN_PAGE_WORDS:
        return " ".join(fitted).strip()

    words = cleaned.split()
    shortened = " ".join(words[:MAX_PAGE_WORDS]).strip()
    last_stop = max(shortened.rfind("."), shortened.rfind("!"), shortened.rfind("?"))
    if last_stop != -1 and _count_words(shortened[: last_stop + 1]) >= MIN_PAGE_WORDS:
        shortened = shortened[: last_stop + 1].strip()
    elif shortened and shortened[-1] not in ".!?":
        shortened += "."
    return shortened


def _default_illustration_prompt(data: CreateStoryInput, page_number: int) -> str:
    return (
        f"Page {page_number} scene for {data.recipient_name} during {data.occasion}: "
        f"a warm, faith-filled family moment showing kindness, hope, and gratitude."
    )


def _page_illustration_prompt(page_text: str, data: CreateStoryInput, page_number: int) -> str:
    """Always derive the page image prompt from the final normalized page text."""
    cleaned = " ".join(page_text.split()).strip()
    if not cleaned:
        return _default_illustration_prompt(data, page_number)
    return (
        f"Page {page_number} illustration for {data.recipient_name} during {data.occasion}. "
        f"Show only this final page scene: {cleaned} "
        "No text, letters, or words in the image. Christian or neutral imagery only. "
        "No bindi, tilak, kumkum, sindoor, forehead marks, or symbols from other religions."
    )


def _expand_page_text(seed_text: str, data: CreateStoryInput, page_number: int, total_pages: int, prior_text: str) -> str:
    values = ", ".join(data.values) if data.values else "love, faith, and gratitude"
    transition = (
        "Building on that moment,"
        if page_number > 1 and prior_text.strip()
        else "As the story begins,"
    )
    opening = seed_text.strip()
    if opening and not opening.endswith((".", "!", "?")):
        opening += "."
    if not opening:
        opening = (
            f"{transition} {data.recipient_name} stepped into this {data.occasion.lower()} with a hopeful heart, "
            "ready to notice God's kindness in ordinary moments."
        )
    paragraph = (
        f"{opening} {transition} {data.recipient_name} leaned on {values}, welcoming encouragement through prayer, kind words, and quiet acts of care. "
        f"The moment deepened the journey and gently carried this {total_pages}-page story toward its next scene with gratitude, peace, and renewed hope."
    ).strip()
    while _count_words(paragraph) < MIN_PAGE_WORDS:
        paragraph += (
            f" This moment helped {data.recipient_name} grow in compassion and trust for what came next."
        )
    return _fit_page_text(paragraph)


def _normalize_story_pages(story: dict, data: CreateStoryInput) -> list[dict]:
    raw_pages = story.get("pages")
    if not isinstance(raw_pages, list):
        raw_pages = []
    normalized: list[dict] = []
    prior_text = ""
    changed = len(raw_pages) != data.page_count
    for idx in range(data.page_count):
        src = raw_pages[idx] if idx < len(raw_pages) and isinstance(raw_pages[idx], dict) else {}
        text = str(src.get("text", "")).strip()
        if _count_words(text) < MIN_PAGE_WORDS:
            changed = True
            text = _expand_page_text(text, data, idx + 1, data.page_count, prior_text)
        if _count_words(text) > MAX_PAGE_WORDS:
            changed = True
            text = _fit_page_text(text)
        if _count_words(text) < MIN_PAGE_WORDS:
            changed = True
            text = _expand_page_text(text, data, idx + 1, data.page_count, prior_text)
        illustration_prompt = _page_illustration_prompt(text, data, idx + 1)
        normalized.append({"text": text, "illustration_prompt": illustration_prompt})
        prior_text = text
    if changed:
        logger.info("normalized story pages requested_count=%d", data.page_count)
    return normalized


async def review_image(data_url: str) -> dict:
    async with REVIEW_CONCURRENCY:
        if _review_database is not None:
            from resource_limits import budget
            async with budget(_review_database, "review"):
                return await _review_image(data_url)
        return await _review_image(data_url)


async def _review_image(data_url: str) -> dict:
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
        return {"ok": out.get("ok") is True, "issues": [str(i) for i in out.get("issues", [])][:6]}
    except Exception as exc:  # noqa: BLE001
        logger.warning("illustration review unavailable (%s)", type(exc).__name__)
        return {"ok": False, "issues": ["review unavailable"], "error": "review unavailable"}


async def regenerate_page_image(book: dict, page_index: int, refs: list[str] | None = None) -> tuple[str, dict]:
    """page_index 0 = cover, 1..N = story pages. Returns (image, review)."""
    if book.get("is_preview") and page_index != 1:
        raise ValueError("Only the sample illustration can be regenerated for a preview")
    prompt = book.get("cover_prompt", book.get("title", "")) if page_index == 0 else book["pages"][page_index - 1].get("illustration_prompt", "")
    img = await _generate_image(
        prompt + " " + RETRY_EMPHASIS,
        book.get("art_style") or "Soft Watercolor",
        refs,
        book.get("photo_notes", ""),
        book.get("photo_metadata", []),
    )
    rev = await review_image(img) if img else {"ok": False, "issues": ["generation failed"]}
    return img, rev


async def _generate_story_json(data: CreateStoryInput) -> dict:
    return await _openai_story_json(data)


async def _generate_image(
    prompt: str,
    art_style: str,
    refs: list[str] | None = None,
    photo_notes: str = "",
    photo_metadata: list[object] | None = None,
) -> str:
    full_prompt = (
        f"{art_style} children's storybook illustration. {prompt}. "
        "Warm, wholesome, reverent Christian family art, soft natural lighting, "
        "gentle earthy palette. Absolutely no text, letters, or words in the image. "
        + CHRISTIAN_VISUAL_RULES
    )
    if refs:
        refs_by_index = ", ".join(f"Image {idx}" for idx in range(1, len(refs) + 1))
        identity_mapping = _reference_identity_mapping(photo_metadata, photo_notes, len(refs))
        full_prompt += (
            f" The uploaded reference photos are {refs_by_index}. Use all of them in this same order as identity references."
            f" Identity mapping (in order): {identity_mapping}."
            " Use each Image N only for its mapped person."
            " Never merge two labeled people into one character, and never invent extra unlabeled people."
            + " When a scene calls for these people, include every uploaded person and preserve each person's identity as closely as possible"
            " (face shape, hair, skin tone, age, and distinguishing features) while rendering them in the requested illustration style."
            " Reference-guided generation improves likeness but may not be pixel-perfect. "
            "Depict them modestly and respectfully. Do not add any forehead marks, dots, or jewelry that are not in the reference photo; "
            "the forehead must be plain and unmarked."
        )
    try:
        return await _openai_image(full_prompt, refs)
    except Exception as exc:  # noqa: BLE001
        logger.warning("[image_gen] openai failed: %s", type(exc).__name__)
    return ""


async def _illustrate_pages(pages: list[dict], data: CreateStoryInput, refs: list[str] | None, first_page: int, on_page_ready=None) -> tuple[list[str], list[dict]]:
    images, flags = [], []
    for offset in range(0, len(pages), IMAGE_BATCH_SIZE):
        batch = pages[offset:offset + IMAGE_BATCH_SIZE]
        batch_images, batch_flags = await _illustrate_batch(batch, data, refs, first_page + offset)
        for index, image in enumerate(batch_images):
            number = first_page + offset + index
            page = {**batch[index], "page_number": number, "image_base64": image,
                    "image_reviewed": bool(image) and not any(f["page"] == number and not f["resolved"] for f in batch_flags)}
            if on_page_ready:
                await on_page_ready(number, page, [f for f in batch_flags if f["page"] == number])
            images.append(page["image_base64"])
        flags.extend(batch_flags)
    return images, flags


async def _illustrate_batch(pages, data, refs, first_page):
    art_style = data.art_style or "Soft Watercolor"
    prompts = [p.get("illustration_prompt", "") for p in pages]
    images = list(await asyncio.gather(*[
        _generate_image(prompt, art_style, refs, data.photo_notes, data.photo_metadata)
        for prompt in prompts
    ]))
    review_flags = []
    reviews = await asyncio.gather(*[review_image(img) for img in images])
    for idx, (img, rev) in enumerate(zip(images, reviews)):
        page_number = first_page + idx
        if not img:
            review_flags.append({"page": page_number, "issues": ["generation failed"], "regenerated": False, "resolved": False})
            continue
        if rev.get("ok", True):
            continue
        retry = await _generate_image(prompts[idx] + " " + RETRY_EMPHASIS, art_style, refs, data.photo_notes, data.photo_metadata)
        retry_rev = await review_image(retry) if retry else {"ok": False, "issues": rev.get("issues", [])}
        if retry and retry_rev.get("ok", True):
            images[idx] = retry
            review_flags.append({"page": page_number, "issues": rev.get("issues", []), "regenerated": True, "resolved": True})
        else:
            if retry:
                images[idx] = retry
            review_flags.append({"page": page_number, "issues": (retry_rev.get("issues") or rev.get("issues", [])), "regenerated": bool(retry), "resolved": False})
    return images, review_flags


async def generate_storybook(
    data: CreateStoryInput, refs: list[str] | None = None, *, preview_only: bool = False,
    on_story_ready=None, on_page_ready=None, resume_book=None,
) -> dict:
    """Generate every story illustration, using photo covers for free previews."""
    story = resume_book if resume_book else await _generate_story_json(data)
    if not story.get("allowed", True):
        raise RefusalError(
            story.get("refusal_message")
            or "This request can't be fulfilled. Try a wholesome, uplifting theme instead."
        )
    pages = [dict(p) for p in story["pages"]] if resume_book else _normalize_story_pages(story, data)
    cover_prompt = story.get("cover_illustration_prompt", story.get("title", ""))
    cover_image = ""
    if on_story_ready and not resume_book:
        await on_story_ready({
            "title": story.get("title", f"A Story for {data.recipient_name}"),
            "subtitle": story.get("subtitle", ""),
            "dedication": _bounded_edit_text(story.get("dedication", "")),
            "closing_blessing": _bounded_edit_text(story.get("closing_blessing", "")),
            "pages": [{**p, "page_number": i + 1, "image_base64": "", "image_reviewed": False} for i, p in enumerate(pages)],
            "text_checkpoint": True,
        })
    if preview_only:
        page_images, review_flags = [], list(story.get("review_flags", [])) if resume_book else []
        for index, page in enumerate(pages):
            if page.get("image_base64") and page.get("image_reviewed"):
                page_images.append(page["image_base64"])
                continue
            images, flags = await _illustrate_pages([page], data, refs, index + 1, on_page_ready)
            page_images.extend(images)
            review_flags = [f for f in review_flags if f["page"] != index + 1] + flags
    else:
        images, review_flags = await _illustrate_pages(
            [{"illustration_prompt": cover_prompt}] + pages, data, refs, 0,
        )
        cover_image, page_images = images[0], images[1:]

    built_pages = []
    for idx, p in enumerate(pages):
        built_pages.append({
            "page_number": idx + 1,
            "text": p.get("text", ""),
            "illustration_prompt": p.get("illustration_prompt", ""),
            "image_base64": page_images[idx] if idx < len(page_images) else "",
            "image_reviewed": bool(
                idx < len(page_images) and page_images[idx]
                and not any(f["page"] == idx + 1 and not f["resolved"] for f in review_flags)
            ),
        })

    return {
        "title": story.get("title", f"A Story for {data.recipient_name}"),
        "subtitle": story.get("subtitle", ""),
        "dedication": _bounded_edit_text(story.get("dedication", "")),
        "cover_image": cover_image,
        "cover_prompt": "" if preview_only else cover_prompt,
        "is_preview": False,
        "pages": built_pages,
        "custom_prayer": story.get("custom_prayer", "") if data.custom_prayer_request.strip() else "",
        "closing_blessing": _bounded_edit_text(story.get("closing_blessing", "")),
        "review_flags": review_flags,
        "needs_review": any(not f["resolved"] for f in review_flags),
    }


async def complete_storybook(
    book: dict, data: CreateStoryInput, refs: list[str] | None = None,
    *, on_page_ready: Callable[[int, dict, list[dict]], Awaitable[None]] | None = None,
) -> dict:
    """Illustrate paid pages without rewriting approved text or the sample."""
    if not book.get("is_paid") or not book.get("is_preview"):
        raise ValueError("Paid preview required for completion")
    pages = [dict(p) for p in book.get("pages", [])]
    if len(pages) != 20 or not pages[0].get("image_base64"):
        raise ValueError("A complete story and approved sample are required")
    if any(not flag.get("resolved", True) for flag in book.get("review_flags", [])):
        raise ValueError("The sample must pass review before completion")
    async def illustrate(index: int):
        images, flags = await _illustrate_pages([pages[index]], data, refs, index + 1)
        pages[index]["image_base64"] = images[0]
        pages[index]["image_reviewed"] = bool(images[0]) and not any(not f["resolved"] for f in flags)
        if on_page_ready:
            await on_page_ready(index + 1, pages[index], flags)
        return flags

    completed_flags = []
    for index in range(1, len(pages)):
        if not (pages[index].get("image_base64") or "").strip():
            completed_flags.append(await illustrate(index))
    flags = list(book.get("review_flags", [])) + [flag for result in completed_flags for flag in result]
    return {
        "pages": pages,
        "is_preview": False,
        "cover_image": "",
        "review_flags": flags,
        "needs_review": any(not f["resolved"] for f in flags),
    }
