import asyncio
import base64
import io
import json
import logging
import os
import re
from typing import Awaitable, Callable

from PIL import Image
import requests

from models import CreateStoryInput
from pricing import STORYBOOK_COVER_PAGES

IMAGE_CONCURRENCY = asyncio.Semaphore(6)
logger = logging.getLogger(__name__)


def _is_christian(tradition: object) -> bool:
    return "non-christian" not in str(tradition or "").strip().lower()

def _story_page_count(data: CreateStoryInput) -> int:
    """Illustrated interior story pages: total page count minus front + back cover."""
    return max(1, data.page_count - STORYBOOK_COVER_PAGES)




STYLE_ANCHOR = (
    "Hand-painted watercolor children's picture-book style: soft rounded characters with warm, gentle, "
    "expressive faces; cozy heartfelt family scenes; a soft earthy palette of cream, sage green, terracotta "
    "and honey gold; warm natural daylight; subtle watercolor paper texture with soft edges. "
    "Character appearance stays consistent from page to page across the whole book. "
)


RETRY_EMPHASIS_CHRISTIAN = (
    "IMPORTANT: the previous attempt contained inappropriate elements. Render a plain unmarked forehead, "
    "no religious symbols other than Christian ones, no text, fully modest and gentle."
)
RETRY_EMPHASIS_NEUTRAL = (
    "IMPORTANT: the previous attempt contained inappropriate elements. Render an ordinary everyday scene with "
    "strictly no religious symbols, buildings, clothing, or gestures anywhere, no text, fully modest and gentle."
)
RETRY_HARDER = (
    "STRICT CORRECTION: every person's hands must rest naturally at their sides, hold an object, or wave — "
    "never pressed together in front of the chest or face. Every forehead must be completely plain and bare. "
    "If the people look Indian or South Asian, resist all default cultural styling: no bindi, tilak, dot, or "
    "decoration on anyone's forehead — the modern family in this story wears none. "
    "Keep the background simple and uncluttered so no shapes can be mistaken for symbols or letters."
)
REVIEW_PROMPT_CHRISTIAN = (
    "You are a content reviewer for a Christian children's storybook publisher. Examine this illustration and "
    "answer ONLY with minified JSON having three keys: foreheads, ok, and issues. "
    "STEP 1 — fill foreheads: a list with one entry per visible person, each {\"person\": \"short description\", "
    "\"mark\": true|false}. Examine every person one by one, looking closely at each forehead for any bindi, tilak, "
    "kumkum, sindoor, dot, jewel, streak, or painted mark — however small or faint. If you cannot clearly see a "
    "forehead, or you are unsure whether it has a mark, set mark=true for that person. "
    "STEP 2 — set ok=false if: any foreheads entry has mark=true; any symbols, idols, deities, garments or "
    "gestures specific to non-Christian religions appear (Hindu, Buddhist, Islamic, occult, zodiac, new-age); "
    "any visible text or letters; the SAME character appears more than once; or any immodest clothing, nudity, "
    "violence, gore, horror, weapons, alcohol, or anything frightening for a child. "
    "STEP 3 — issues: a short string per problem found. Otherwise ok=true with an empty issues list."
)
REVIEW_PROMPT_NEUTRAL = (
    "You are a content reviewer for a secular children's storybook publisher. Examine this illustration and "
    "answer ONLY with minified JSON having three keys: foreheads, ok, and issues. "
    "STEP 1 — fill foreheads: a list with one entry per visible person, each {\"person\": \"short description\", "
    "\"mark\": true|false}. Examine every person one by one, looking closely at each forehead for any dot, jewel, "
    "streak, or painted mark — however small or faint. If you cannot clearly see a forehead, or you are unsure "
    "whether it has a mark, set mark=true for that person. "
    "STEP 2 — set ok=false if: any foreheads entry has mark=true; any religious symbol, building, garment or "
    "gesture of ANY faith appears (cross, crucifix, church, chapel, Bible, halo, angel, praying hands, bindi, "
    "tilak, kumkum, sindoor, idol, deity, statue, zodiac, occult or new-age imagery); any visible text or letters; "
    "the SAME character appears more than once; or any immodesty, nudity, violence, gore, horror, weapons, "
    "alcohol, or anything frightening for a child. "
    "STEP 3 — issues: a short string per problem found. Otherwise ok=true with an empty issues list."
)
CHRISTIAN_VISUAL_RULES = (
    "This is a Christian storybook: every character in the scene — men, women, children and babies — must have "
    "a completely plain, bare forehead. Strictly NO bindi, tilak, kumkum, sindoor, or any forehead dot, jewel, "
    "streak or painted mark on anyone, even if a reference photo shows one. Do NOT include symbols, garments, "
    "idols, or imagery from other religions (no Hindu, Buddhist, Islamic, or occult symbols, no statues of "
    "deities, no zodiac). Christian imagery "
    "such as a simple cross, church, open Bible, praying hands, dove, or candlelight is welcome when it fits the scene. "
    "Hands not in prayer rest naturally at the sides or hold objects. "
    "Clothing is modest, everyday, Western or culturally neutral."
)
NEUTRAL_VISUAL_BASE = (
    "This is a non-religious storybook: show ordinary modern family life only. Strictly NO crosses, crucifixes, "
    "churches, chapels, Bibles, halos, angels, praying hands, candles used religiously, religious garments, or any "
    "religious symbol, building or decoration of ANY religion anywhere in the scene — including on walls, in "
    "windows, and in the background. "
)
NEUTRAL_FOREHEAD_STRICT = (
    "Every character in the scene — men, women, children and babies — has a completely plain, bare forehead: "
    "no bindi, tilak, kumkum, sindoor, dot, jewel, sticker or painted mark of any kind, even if a reference photo "
    "shows one — remove it, and "
)
NEUTRAL_VISUAL_TAIL = (
    "hands rest naturally at their sides, wave, or hold objects — never pressed together in front of the "
    "chest or face. Just warm everyday people in warm everyday places."
)
NEUTRAL_VISUAL_RULES = NEUTRAL_VISUAL_BASE + NEUTRAL_FOREHEAD_STRICT + NEUTRAL_VISUAL_TAIL

DETECT_BINDI_PROMPT = (
    "Examine this photo of a person. Answer ONLY with minified JSON {\"bindi\": true|false, \"male\": true|false|null}. "
    "bindi=true only if a decorative forehead dot or mark (bindi, tilak, kumkum, sindoor) is clearly visible on the "
    "person. male=true if the person is clearly male, false if clearly female, null if unclear."
)
MALE_ROLE_KEYWORDS = ("father", "dad", "husband", "brother", "son", "grandfather", "grandpa", "uncle", "man", "boy", "male")


def _neutral_rules(bindi_policy: str = "") -> str:
    if bindi_policy:
        return NEUTRAL_VISUAL_BASE + bindi_policy + " " + NEUTRAL_VISUAL_TAIL
    return NEUTRAL_VISUAL_RULES


def _bindi_policy(bindi_map: list[bool], photo_metadata: list[object] | None) -> str:
    allowed: list[str] = []
    meta = photo_metadata or []
    for idx, ok in enumerate(bindi_map):
        if not ok:
            continue
        entry = meta[idx] if idx < len(meta) else None
        name = _meta_value(entry, "person_name") if entry else ""
        role = _meta_value(entry, "role") if entry else ""
        label = f"{name} ({role})" if name and role else (name or role or f"the person in Image {idx + 1}")
        allowed.append(label)
    if not allowed:
        return ""
    return (
        "Forehead decorations follow the customer's own photos: ONLY " + ", ".join(allowed)
        + " may be drawn with a small bindi, because their uploaded photo shows one. Every other person — and "
        "every man or boy without exception — must have a completely bare forehead."
    )


async def detect_photo_bindis(refs: list[str] | None, photo_metadata: list[object] | None = None) -> list[bool]:
    """Per-photo check: may this person be drawn with a bindi? True only when the uploaded photo clearly
    shows one AND the person is not male. Any failure defaults to False (never add one)."""
    if not refs or not OPENAI_KEY:
        return []
    meta = photo_metadata or []

    async def one(idx: int, ref: str) -> bool:
        entry = meta[idx] if idx < len(meta) else None
        role = _meta_value(entry, "role").lower() if entry else ""
        if any(k in role for k in MALE_ROLE_KEYWORDS):
            return False
        try:
            r = await _openai_client().chat.completions.create(
                model=OPENAI_TEXT_MODEL,
                messages=[{"role": "user", "content": [
                    {"type": "text", "text": DETECT_BINDI_PROMPT},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{ref}"}},
                ]}],
                response_format={"type": "json_object"},
            )
            out = _parse_json(r.choices[0].message.content or "{}")
            if out.get("male") is True:
                return False
            return bool(out.get("bindi", False))
        except Exception as exc:  # noqa: BLE001
            print(f"[bindi_detect] failed for photo {idx + 1}: {str(exc)[:120]}")
            return False

    return list(await asyncio.gather(*[one(i, ref) for i, ref in enumerate(refs)]))


# Use EMERGENT_LLM_KEY for image generation (the platform-managed key that works through the
# Emergent proxy). Fall back to OPENAI_API_KEY for text if set, since the proxy also accepts it.
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")
OPENAI_KEY = EMERGENT_LLM_KEY or os.environ.get("OPENAI_API_KEY", "")
OPENAI_TEXT_MODEL = os.environ.get("OPENAI_TEXT_MODEL", "gpt-4o")
OPENAI_IMAGE_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-2")
OPENAI_API_BASE = os.environ.get("OPENAI_API_BASE", "https://integrations.emergentagent.com/llm/v1")
MIN_PAGE_WORDS = 35
MAX_PAGE_WORDS = 50


def _openai_client():
    from openai import AsyncOpenAI
    return AsyncOpenAI(api_key=OPENAI_KEY, base_url=OPENAI_API_BASE, timeout=180.0, max_retries=1)


def _compress(mime: str, b64: str) -> str:
    try:
        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
        img.thumbnail((1024, 1024))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=86, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return f"data:{mime};base64,{b64}"

CONTENT_POLICY_CHRISTIAN = (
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
CONTENT_POLICY_NEUTRAL = (
    "You are a personalized family storybook generator. "
    "You create ONLY wholesome, uplifting, family-friendly stories that celebrate universal values "
    "such as love, kindness, forgiveness, hope, gratitude, family, joy, and courage. "
    "The audience is adults creating personalized gifts for their loved ones. "
    "The customer chose a NON-RELIGIOUS book: never mention God, prayer, faith, blessings, scripture, "
    "churches, or any religious figures, places, or practices. "
    "NEVER produce vulgar, sexually explicit, pornographic, hateful, graphically violent, or otherwise "
    "inappropriate content, and never content that exploits or sexualizes children. "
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
    return f"""Create a personalized {"Christian" if _is_christian(data.tradition) else "NON-RELIGIOUS family"} storybook as a JSON object.

Recipient name: {data.recipient_name}
Relationship to recipient: {data.relationship or "not specified"}
Occasion: {data.occasion}
Tradition selected by customer: {data.tradition}
Values / themes to celebrate (weave them into the narrative naturally — NEVER list them as words in the story text): {values}
Tone: {data.tone}
Extra personal details: {data.details or "none"}
People shown in the customer's reference photos: {_reference_identity_mapping(data.photo_metadata, data.photo_notes, len(data.photo_ids))}
Number of story pages: EXACTLY {_story_page_count(data)} — the "pages" array MUST contain exactly {_story_page_count(data)} items, no more and no fewer (the front cover, back cover, dedication, and closing blessing are separate and do not count as story pages; the book is {data.page_count} pages in total including both covers).
Bible verse rule: {verse_block}
Custom prayer rule: {prayer_block}

Return ONLY valid minified JSON (no markdown fences) with exactly this schema:
{{
  "allowed": true,
  "refusal_message": "",
  "title": "short evocative storybook title",
  "subtitle": "a gentle one-line subtitle",
  "dedication": "1-2 sentence dedication addressed to {data.recipient_name}, at most 300 characters",
  "cover_illustration_prompt": "vivid visual description for the cover art, no text in image; {"describe only Christian or neutral imagery (never bindis, tilaks, or symbols of other religions)" if _is_christian(data.tradition) else "describe only ordinary, non-religious everyday imagery (absolutely no crosses, churches, Bibles, or religious symbols of any religion)"}",
  "pages": [
    {{"text": "one complete, coherent story paragraph of about 40-50 words with concrete details and emotional progression that fits on one page without overflow or scrolling", "illustration_prompt": "vivid visual scene description based on that final page text, no text/words in the image, {"Christian or neutral imagery only (no bindi/tilak or other religions' symbols)" if _is_christian(data.tradition) else "ordinary non-religious imagery only (no crosses, churches, or religious symbols of any religion)"}"}}
  ],
  "custom_prayer": "",
  "closing_blessing": "a short closing blessing or prayer, at most 300 characters (do NOT quote a specific verse unless the customer supplied one)"
}}

Rules:
- "pages" MUST contain exactly {_story_page_count(data)} items.
- The story must be a single flowing narrative celebrating the chosen values and occasion, personalized with the recipient's name.
- Each page text must be substantial: a coherent paragraph around 40-50 words that fits a single illustrated page without scrolling or overflow, not a short fragment.
- Each page's illustration prompt must match that page's final paragraph content.
- Dedication and closing blessing must each be at most 300 characters, including spaces.
- The full story arc should progress naturally from page 1 to page {_story_page_count(data)}.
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
        messages=[{"role": "system", "content": CONTENT_POLICY_CHRISTIAN if _is_christian(data.tradition) else CONTENT_POLICY_NEUTRAL}, {"role": "user", "content": _build_prompt(data)}],
        response_format={"type": "json_object"},
    )
    return _parse_json(r.choices[0].message.content or "{}")


async def _gemini_image(client: object, full_prompt: str, refs: list[str] | None, style_ref: str | None = None) -> str:
    """Image generation through Gemini image models (Nano Banana family) via chat completions."""
    content: list[dict] = [{"type": "text", "text": "Generate an image: " + full_prompt}]
    for ref in (refs or []):
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{ref}"}})
    if style_ref:
        content.append({"type": "image_url", "image_url": {"url": style_ref}})
    async with IMAGE_CONCURRENCY:
        try:
            r = await client.chat.completions.create(
                model=OPENAI_IMAGE_MODEL,
                messages=[{"role": "user", "content": content}],
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("[image_gen] gemini image generation failed for model %s: %s", OPENAI_IMAGE_MODEL, str(exc)[:180])
            return ""
    msg = r.choices[0].message if r.choices else None
    images = getattr(msg, "images", None) or []
    if not images:
        logger.warning("[image_gen] gemini returned no images for model %s", OPENAI_IMAGE_MODEL)
        return ""
    url = images[0].get("image_url", {}).get("url", "") if isinstance(images[0], dict) else ""
    if not url.startswith("data:image/"):
        logger.warning("[image_gen] gemini returned unexpected image payload")
        return ""
    try:
        b64 = url.split(",", 1)[1]
        base64.b64decode(b64, validate=True)
        return _compress("image/jpeg", b64)
    except Exception:  # noqa: BLE001
        logger.warning("[image_gen] invalid base64 image payload from gemini for model %s", OPENAI_IMAGE_MODEL)
        return ""


async def _openai_image(full_prompt: str, refs: list[str] | None, style_ref: str | None = None) -> str:
    client = _openai_client()
    if "gemini" in OPENAI_IMAGE_MODEL.lower():
        return await _gemini_image(client, full_prompt, refs, style_ref=style_ref)
    if style_ref:
        style_b64 = style_ref.split(",", 1)[1] if style_ref.startswith("data:") else style_ref
        refs = list(refs or []) + [style_b64]
    req = {
        "model": OPENAI_IMAGE_MODEL,
        "prompt": full_prompt,
        "quality": "medium",
        "size": "1024x1024",
        "n": 1,
    }

    def _decoded_reference_files() -> list[io.BytesIO]:
        decoded: list[io.BytesIO] = []
        for idx, ref in enumerate(refs or [], start=1):
            try:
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
        res = None
        if refs:
            reference_files = _decoded_reference_files()
            if reference_files:
                edit_req = {**req, "quality": "high"}
                try:
                    res = await client.images.edit(
                        **edit_req,
                        image=reference_files,
                        input_fidelity="high",
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.warning("[image_gen] photo edit failed for model %s, falling back to plain generation: %s", OPENAI_IMAGE_MODEL, str(exc)[:180])
            else:
                logger.warning("[image_gen] no usable reference image payloads; falling back to text-only image generation")
        if res is None:
            try:
                res = await client.images.generate(**req, response_format="b64_json")
            except Exception as exc:  # noqa: BLE001
                logger.warning("[image_gen] b64 response request failed for model %s: %s", OPENAI_IMAGE_MODEL, str(exc)[:180])
                try:
                    res = await client.images.generate(**req)
                except Exception as retry_exc:  # noqa: BLE001
                    logger.warning("[image_gen] openai image generation failed for model %s: %s", OPENAI_IMAGE_MODEL, str(retry_exc)[:180])
                    return ""
    items = getattr(res, "data", None) or []
    if not items:
        logger.warning("[image_gen] openai returned no image data for model %s", OPENAI_IMAGE_MODEL)
        return ""

    item = items[0]
    b64_json = item.get("b64_json") if isinstance(item, dict) else getattr(item, "b64_json", None)
    if b64_json:
        try:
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
            fetched = await asyncio.to_thread(requests.get, image_url, timeout=60)
            fetched.raise_for_status()
            mime = (fetched.headers.get("content-type") or "image/jpeg").split(";", 1)[0].strip().lower()
            if not mime.startswith("image/"):
                logger.warning("[image_gen] openai image url returned non-image content-type: %s", mime)
                return ""
            return _compress(mime, base64.b64encode(fetched.content).decode())
        except Exception as exc:  # noqa: BLE001
            logger.warning("[image_gen] failed to fetch openai image url: %s", str(exc)[:180])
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
    mood = "a warm, faith-filled family moment" if _is_christian(data.tradition) else "a warm, joyful everyday family moment"
    return (
        f"Page {page_number} scene for {data.recipient_name} during {data.occasion}: "
        f"{mood} showing kindness, hope, and gratitude."
    )


def _page_illustration_prompt(page_text: str, data: CreateStoryInput, page_number: int) -> str:
    """Always derive the page image prompt from the final normalized page text."""
    cleaned = " ".join(page_text.split()).strip()
    if not cleaned:
        return _default_illustration_prompt(data, page_number)
    imagery_rules = (
        "Christian or neutral imagery only. "
        "No bindi, tilak, kumkum, sindoor, forehead marks, or symbols from other religions."
        if _is_christian(data.tradition)
        else "Ordinary non-religious everyday imagery only. Absolutely no crosses, churches, Bibles, "
        "halos, angels, praying hands, or religious symbols of any religion anywhere in the scene. "
        "Men and boys have bare foreheads (no bindi or tilak); a bindi on a woman or girl is fine."
    )
    return (
        f"Page {page_number} illustration for {data.recipient_name} during {data.occasion}. "
        f"Show only this final page scene: {cleaned} "
        f"Composition: {data.recipient_name} is the ACTIVE subject — they perform the action the scene "
        f"describes while other characters react or receive it; never reverse who does what. "
        f"Include every character the scene mentions: if the text mentions someone who is not in the reference "
        f"photos (such as a friend, classmate, teacher, grandparent, or pet), draw them as a new character who "
        f"fits the scene — never replace a mentioned character with the child's parents or skip them. "
        f"Any book, card, sign, or paper in the scene shows only abstract shapes and doodles — never letters. "
        f"No text, letters, or words in the image. {imagery_rules}"
    )


def _expand_page_text(seed_text: str, data: CreateStoryInput, page_number: int, total_pages: int, prior_text: str) -> str:
    christian = _is_christian(data.tradition)
    value_words = [v.strip().lower().replace("god", "God") for v in (data.values or []) if v.strip()][:2]
    if not value_words:
        value_words = ["love", "kindness"] if not christian else ["love", "faith"]
    phrase = " and ".join(value_words)

    opening = seed_text.strip()
    if opening and not opening.endswith((".", "!", "?")):
        opening += "."

    # If the model's paragraph is already good, keep it untouched — padding is only for real gaps.
    if _count_words(opening) >= MIN_PAGE_WORDS:
        return _fit_page_text(opening)

    if not opening:
        if christian:
            opening = (
                f"As the story continues, {data.recipient_name} stepped into this {data.occasion.lower()} "
                "with a hopeful heart, ready to notice God's kindness in ordinary moments."
            )
        else:
            opening = (
                f"As the story continues, {data.recipient_name} stepped into this {data.occasion.lower()} "
                "with a bright and hopeful heart, ready for a day full of small happy surprises."
            )

    closings_christian = [
        f"Through it all, {phrase} quietly guided every choice, and the day grew warmer with each kind word shared.",
        f"With {phrase} tucked close to the heart, {data.recipient_name} smiled at what the next page might bring.",
        f"Moments like this reminded {data.recipient_name} how {phrase} can brighten even the simplest day.",
    ]
    closings_neutral = [
        f"Through it all, {phrase} quietly guided every choice, and the day grew brighter with each laugh shared.",
        f"With {phrase} leading the way, {data.recipient_name} wondered what surprise the next page would bring.",
        f"Moments like this reminded {data.recipient_name} how {phrase} make ordinary days feel magical.",
    ]
    closings = closings_christian if christian else closings_neutral
    closing = closings[(page_number - 1) % len(closings)]

    paragraph = f"{opening} {closing}".strip()
    if _count_words(paragraph) < MIN_PAGE_WORDS:
        paragraph += (
            f" Everyone around {data.recipient_name} felt the joy of simply being together."
        )
    return _fit_page_text(paragraph)


def _normalize_story_pages(story: dict, data: CreateStoryInput) -> list[dict]:
    raw_pages = story.get("pages")
    if not isinstance(raw_pages, list):
        raw_pages = []
    normalized: list[dict] = []
    prior_text = ""
    story_count = _story_page_count(data)
    changed = len(raw_pages) != story_count
    for idx in range(story_count):
        src = raw_pages[idx] if idx < len(raw_pages) and isinstance(raw_pages[idx], dict) else {}
        text = str(src.get("text", "")).strip()
        if _count_words(text) < MIN_PAGE_WORDS:
            changed = True
            text = _expand_page_text(text, data, idx + 1, story_count, prior_text)
        if _count_words(text) > MAX_PAGE_WORDS:
            changed = True
            text = _fit_page_text(text)
        if _count_words(text) < MIN_PAGE_WORDS:
            changed = True
            text = _expand_page_text(text, data, idx + 1, story_count, prior_text)
        illustration_prompt = _page_illustration_prompt(text, data, idx + 1)
        normalized.append({"text": text, "illustration_prompt": illustration_prompt})
        prior_text = text
    if changed:
        print(f"[story_gen] normalized pages to requested_count={story_count}")
    return normalized


def _review_prompt(christian: bool, bindi_allow: str = "") -> str:
    if christian:
        return REVIEW_PROMPT_CHRISTIAN
    if bindi_allow:
        return REVIEW_PROMPT_NEUTRAL + (
            " EXCEPTION FOR THIS BOOK: " + bindi_allow + " Still record every forehead mark truthfully in the "
            "foreheads list, but a small bindi on one of those allowed people does NOT make ok=false — it "
            "overrides STEP 2 for those people only. A forehead mark on ANYONE else — and on every man or boy "
            "without exception — or any uncertainty about an extra mark means ok=false."
        )
    return REVIEW_PROMPT_NEUTRAL


ZOOM_AUDIT_PROMPT = (
    "This is a zoomed-in crop of one person's forehead area from a watercolor children's book illustration. "
    "Answer ONLY with minified JSON {\"mark\": true|false}. mark=true ONLY if there is a deliberate decorative "
    "forehead ornament: a distinct dot, jewel, or painted mark (bindi/tilak) centered between the eyebrows, "
    "clearly separate from the painted skin texture. mark=false for ordinary watercolor brush texture, paint "
    "dapple, shading, hair strands, or skin-tone variation. When it is just paint texture, mark=false."
)

BOX_PROMPT_SUFFIX = (
    " Also include a fourth key boxes: a list with one entry per visible person, each {\"person\": \"short "
    "description\", \"box\": [x0, y0, x1, y1]} where box is the person's approximate head-and-face region as "
    "normalized floats between 0 and 1."
)


def _forehead_crops(data_url: str, boxes: list) -> list[str]:
    """Top-of-head crops, upscaled, so small forehead marks become visible to the reviewer."""
    try:
        header, b64 = data_url.split(",", 1)
        img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
        w, h = img.size
        crops = []
        for b in boxes[:6]:
            box = b.get("box") if isinstance(b, dict) else None
            if not (isinstance(box, list) and len(box) == 4):
                continue
            x0, y0, x1, y1 = [float(v) for v in box]
            if not (0 <= x0 < x1 <= 1.01 and 0 <= y0 < y1 <= 1.01):
                continue
            bw, bh = (x1 - x0) * w, (y1 - y0) * h
            cx, top = x0 * w, y0 * h
            left = max(0, int(cx - bw * 0.15))
            right = min(w, int(cx + bw * 1.15))
            bottom = min(h, int(top + bh * 0.55))
            crop = img.crop((left, max(0, int(top - bh * 0.05)), right, bottom))
            crop = crop.resize((crop.width * 3, crop.height * 3), Image.LANCZOS)
            buf = io.BytesIO()
            crop.save(buf, "JPEG", quality=88)
            crops.append("data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode())
        return crops
    except Exception as exc:  # noqa: BLE001
        print(f"[review] forehead crop failed: {str(exc)[:120]}")
        return []


async def _forehead_zoom_audit(data_url: str, boxes: list) -> list[str]:
    issues: list[str] = []
    crops = _forehead_crops(data_url, boxes)
    for i, crop in enumerate(crops):
        person = boxes[i].get("person", f"person {i + 1}") if isinstance(boxes[i], dict) else f"person {i + 1}"
        try:
            r = await _openai_client().chat.completions.create(
                model=OPENAI_TEXT_MODEL,
                messages=[{"role": "user", "content": [
                    {"type": "text", "text": ZOOM_AUDIT_PROMPT},
                    {"type": "image_url", "image_url": {"url": crop, "detail": "high"}},
                ]}],
                response_format={"type": "json_object"},
            )
            out = _parse_json(r.choices[0].message.content or "{}")
            if out.get("mark"):
                issues.append(f"forehead mark on {person} (zoom check)")
        except Exception:  # noqa: BLE001
            continue
    return issues


async def review_image(data_url: str, christian: bool = True, bindi_allow: str = "") -> dict:
    if not data_url:
        return {"ok": True, "issues": []}
    try:
        prompt = _review_prompt(christian, bindi_allow) + BOX_PROMPT_SUFFIX
        r = await _openai_client().chat.completions.create(
            model=OPENAI_TEXT_MODEL,
            messages=[{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
            ]}],
            response_format={"type": "json_object"},
        )
        out = _parse_json(r.choices[0].message.content or "{}")
        ok = bool(out.get("ok", True))
        issues = [str(i) for i in out.get("issues", [])][:6]
        if ok and not bindi_allow:
            zoom_issues = await _forehead_zoom_audit(data_url, out.get("boxes") or [])
            if zoom_issues:
                ok, issues = False, (issues + zoom_issues)[:6]
        return {"ok": ok, "issues": issues}
    except Exception as exc:  # noqa: BLE001
        print(f"[review] openai failed: {str(exc)[:120]}")
        return {"ok": True, "issues": [], "error": "review unavailable"}


async def regenerate_page_image(book: dict, page_index: int, refs: list[str] | None = None) -> tuple[str, dict]:
    """page_index 0 = cover, 1..N = story pages. Returns (image, review)."""
    if book.get("is_preview") and page_index != 1:
        raise ValueError("Only the sample illustration can be regenerated for a preview")
    prompt = book.get("cover_prompt", book.get("title", "")) if page_index == 0 else book["pages"][page_index - 1].get("illustration_prompt", "")
    christian = _is_christian(book.get("tradition", "Christian"))
    retry_note = RETRY_EMPHASIS_CHRISTIAN if christian else RETRY_EMPHASIS_NEUTRAL
    bindi_policy = ""
    opted_out = bool((book.get("generation_input") or {}).get("no_forehead_marks"))
    if not christian and refs and not opted_out:
        bindi_map = await detect_photo_bindis(refs, book.get("photo_metadata", []))
        bindi_policy = _bindi_policy(bindi_map, book.get("photo_metadata", []))
    img = await _generate_image(
        prompt + " " + retry_note,
        book.get("art_style") or "Soft Watercolor",
        refs,
        book.get("photo_notes", ""),
        book.get("photo_metadata", []),
        christian=christian,
        bindi_policy=bindi_policy,
        style_ref=book.get("cover_image") or None if page_index > 0 else None,
    )
    rev = await review_image(img, christian=christian, bindi_allow=bindi_policy) if img else {"ok": False, "issues": ["generation failed"]}
    return img, rev


async def _generate_story_json(data: CreateStoryInput) -> dict:
    return await _openai_story_json(data)


async def _generate_image(
    prompt: str,
    art_style: str,
    refs: list[str] | None = None,
    photo_notes: str = "",
    photo_metadata: list[object] | None = None,
    christian: bool = True,
    bindi_policy: str = "",
    style_ref: str | None = None,
) -> str:
    if christian:
        mood = "Warm, wholesome, reverent Christian family art, soft natural lighting, gentle earthy palette. "
        rules = CHRISTIAN_VISUAL_RULES
    else:
        mood = "Warm, wholesome everyday family art, soft natural lighting, gentle earthy palette. "
        rules = _neutral_rules(bindi_policy)
    if christian:
        forehead_prefix = (
            "every person's forehead is completely bare — no bindi, tilak, dot, jewel, streak or painted mark on "
            "anyone, man, woman, child or baby, even if a reference photo shows one"
        )
        forehead_final = (
            "every single character — man, woman, child, baby — has a completely bare forehead with no dot or "
            "decoration"
        )
        ref_forehead = (
            "Do not add any forehead mark, and remove any bindi, tilak, dot or jewel that appears on a forehead in "
            "a reference photo: every forehead in the illustration must be plain and unmarked."
        )
    else:
        if bindi_policy:
            forehead_prefix = (
                "forehead decorations follow the customer's photos exactly: a small bindi ONLY on the people whose "
                "uploaded photo shows one; every other person — and every man or boy without exception — has a "
                "completely bare forehead"
            )
            forehead_final = (
                "a bindi appears only on the people whose reference photo shows one; everyone else, and every man "
                "or boy, has a completely bare forehead"
            )
            ref_forehead = (
                "Keep a small bindi ONLY on a person whose reference photo clearly shows one; remove every other "
                "forehead mark. A man's or boy's forehead must be plain and unmarked even if his reference photo "
                "shows one."
            )
        else:
            forehead_prefix = (
                "every person's forehead is completely bare — no bindi, tilak, dot, jewel, streak or painted mark "
                "on anyone, man, woman, child or baby, even if a reference photo shows one"
            )
            forehead_final = (
                "every single character — man, woman, child, baby — has a completely bare forehead with no dot or "
                "decoration"
            )
            ref_forehead = (
                "Do not add any forehead mark, and remove any bindi, tilak, dot or jewel that appears on a forehead "
                "in a reference photo: every forehead in the illustration must be plain and unmarked."
            )
    full_prompt = (
        "CRITICAL RULES, override everything else: " + forehead_prefix + "; each character appears EXACTLY ONCE "
        "in the scene (never draw the same person twice). "
        + STYLE_ANCHOR
        + f"Chosen rendering style: {art_style}. {prompt}. "
        + mood +
        "Absolutely no text, letters, or words in the image. "
        + rules
        + " FINAL CHECK BEFORE RENDERING: no text anywhere in the image; " + forehead_final + "; and no person "
        "appears more than once in the scene."
    )
    if style_ref:
        full_prompt += (
            " The LAST reference image is this book's illustrated cover: copy those illustrated faces EXACTLY — "
            "same eyes, eyebrows, smile, face shape, skin tone, hairstyle and hair color for each person — so "
            "the characters are identical on every page of the book."
        )
    if refs:
        refs_by_index = ", ".join(f"Image {idx}" for idx in range(1, len(refs) + 1))
        identity_mapping = _reference_identity_mapping(photo_metadata, photo_notes, len(refs))
        full_prompt += (
            f" The uploaded reference photos are {refs_by_index}. Use all of them in this same order as identity references."
            f" Identity mapping (in order): {identity_mapping}."
            " Use each Image N only for its mapped person."
            " Never merge two labeled people into one character, and never invent extra unlabeled people."
            " When a scene calls for these people, include every uploaded person. "
            "These are portraits of a real family: each illustrated person must be clearly recognizable as the"
            " same individual from their reference photo — match face shape, eyes, smile, skin tone, hairstyle,"
            " hair color, age and build closely enough that the family recognizes themselves at first glance."
            " Do not genericize, beautify, slim, age, or restyle anyone's features."
            " Depict them modestly and respectfully. Resist default cultural styling: apply forehead decoration "
            "only where the rules above explicitly allow it — never out of habit. " + ref_forehead
        )
    try:
        return await _openai_image(full_prompt, refs, style_ref=style_ref)
    except Exception as exc:  # noqa: BLE001
        logger.warning("[image_gen] openai failed: %s", str(exc)[:120])
    return ""


async def _illustrate_pages(pages: list[dict], data: CreateStoryInput, refs: list[str] | None, first_page: int) -> tuple[list[str], list[dict]]:
    art_style = data.art_style or "Soft Watercolor"
    christian = _is_christian(data.tradition)
    retry_note = RETRY_EMPHASIS_CHRISTIAN if christian else RETRY_EMPHASIS_NEUTRAL
    bindi_policy = ""
    if not christian and refs and not getattr(data, "no_forehead_marks", False):
        bindi_map = await detect_photo_bindis(refs, data.photo_metadata)
        bindi_policy = _bindi_policy(bindi_map, data.photo_metadata)
        if bindi_policy:
            print(f"[bindi_detect] allowed: {bindi_policy[:120]}")
    prompts = [p.get("illustration_prompt", "") for p in pages]
    # Cover first: its illustrated faces become the anchor reference for every page.
    cover_image = await _generate_image(prompts[0], art_style, refs, data.photo_notes, data.photo_metadata, christian=christian, bindi_policy=bindi_policy)
    images = [cover_image] + list(await asyncio.gather(*[
        _generate_image(prompt, art_style, refs, data.photo_notes, data.photo_metadata, christian=christian, bindi_policy=bindi_policy, style_ref=cover_image or None)
        for prompt in prompts[1:]
    ]))
    review_flags = []
    reviews = await asyncio.gather(*[review_image(img, christian=christian, bindi_allow=bindi_policy) for img in images])
    for idx, (img, rev) in enumerate(zip(images, reviews)):
        page_number = first_page + idx
        if not img:
            review_flags.append({"page": page_number, "issues": ["generation failed"], "regenerated": False, "resolved": False})
            continue
        if rev.get("ok", True):
            continue
        resolved = False
        final_issues = rev.get("issues", [])
        for attempt, emphasis in enumerate((retry_note, retry_note + " " + RETRY_HARDER), start=1):
            retry = await _generate_image(prompts[idx] + " " + emphasis, art_style, refs, data.photo_notes, data.photo_metadata, christian=christian, bindi_policy=bindi_policy, style_ref=(cover_image or None) if idx > 0 else None)
            retry_rev = await review_image(retry, christian=christian, bindi_allow=bindi_policy) if retry else {"ok": False, "issues": final_issues}
            if retry:
                images[idx] = retry
            if retry and retry_rev.get("ok", True):
                resolved = True
                break
            final_issues = retry_rev.get("issues") or final_issues
        review_flags.append({"page": page_number, "issues": final_issues, "regenerated": resolved or bool(images[idx]), "resolved": resolved})
    return images, review_flags


async def generate_storybook(
    data: CreateStoryInput, refs: list[str] | None = None, *, preview_only: bool = False,
) -> dict:
    """Generate every story illustration, using photo covers for free previews."""
    story = await _generate_story_json(data)
    if not story.get("allowed", True):
        raise RefusalError(
            story.get("refusal_message")
            or "This request can't be fulfilled. Try a wholesome, uplifting theme instead."
        )
    pages = _normalize_story_pages(story, data)
    cover_prompt = story.get("cover_illustration_prompt", story.get("title", ""))
    cover_image = ""
    if preview_only:
        page_images, review_flags = await _illustrate_pages(pages, data, refs, 1)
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


async def retry_failed_illustrations(
    book: dict, data: CreateStoryInput, refs: list[str] | None, page_numbers: list[int],
) -> dict:
    """Re-illustrate only the given failed pages, keeping the story text and every other image."""
    pages = [dict(p) for p in book.get("pages", [])]
    targets = sorted({n for n in page_numbers if 1 <= n <= len(pages)})
    if not targets:
        raise ValueError("No failed illustrations to retry")
    images, new_flags = await _illustrate_pages([pages[n - 1] for n in targets], data, refs, 0)
    new_flags = [{**flag, "page": targets[flag["page"]]} for flag in new_flags]
    for number, image in zip(targets, images):
        pages[number - 1]["image_base64"] = image
        pages[number - 1]["image_reviewed"] = bool(image) and not any(
            f["page"] == number and not f["resolved"] for f in new_flags
        )
    flags = [f for f in book.get("review_flags", []) if f.get("page") not in targets] + new_flags
    return {
        "pages": pages,
        "review_flags": flags,
        "needs_review": any(not f.get("resolved", True) for f in flags),
    }


async def complete_storybook(
    book: dict, data: CreateStoryInput, refs: list[str] | None = None,
    *, on_page_ready: Callable[[int, dict, list[dict]], Awaitable[None]] | None = None,
) -> dict:
    """Illustrate paid pages without rewriting approved text or the sample."""
    if not book.get("is_paid") or not book.get("is_preview"):
        raise ValueError("Paid preview required for completion")
    pages = [dict(p) for p in book.get("pages", [])]
    if len(pages) != _story_page_count(data) or not pages[0].get("image_base64"):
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

    tasks = [
        asyncio.create_task(illustrate(index))
        for index in range(1, len(pages))
        if not (pages[index].get("image_base64") or "").strip()
    ]
    try:
        completed_flags = await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
    flags = list(book.get("review_flags", [])) + [flag for result in completed_flags for flag in result]
    return {
        "pages": pages,
        "is_preview": False,
        "cover_image": "",
        "review_flags": flags,
        "needs_review": any(not f["resolved"] for f in flags),
    }
