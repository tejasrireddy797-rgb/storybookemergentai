import asyncio
import base64
import io
import json
import os
import uuid

from emergentintegrations.llm.chat import LlmChat, UserMessage
from PIL import Image

from models import CreateStoryInput

API_KEY = os.environ.get("EMERGENT_LLM_KEY")
IMAGE_CONCURRENCY = asyncio.Semaphore(6)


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
Number of story pages: {data.page_count}
Bible verse rule: {verse_block}
Custom prayer rule: {prayer_block}

Return ONLY valid minified JSON (no markdown fences) with exactly this schema:
{{
  "allowed": true,
  "refusal_message": "",
  "title": "short evocative storybook title",
  "subtitle": "a gentle one-line subtitle",
  "dedication": "1-2 sentence dedication addressed to {data.recipient_name}",
  "cover_illustration_prompt": "vivid visual description for the cover art, no text in image",
  "pages": [
    {{"text": "2-4 warm sentences of story for this page", "illustration_prompt": "vivid visual scene description, no text/words in the image"}}
  ],
  "custom_prayer": "",
  "closing_blessing": "a short closing blessing or prayer (do NOT quote a specific verse unless the customer supplied one)"
}}

Rules:
- "pages" MUST contain exactly {data.page_count} items.
- The story must be a single flowing narrative celebrating the chosen values and occasion, personalized with the recipient's name.
- Keep language wholesome and age-inclusive.
- If (and ONLY if) the request violates the content policy, set "allowed" to false, put a kind refusal plus a wholesome alternative suggestion in "refusal_message", and leave the other fields empty."""


async def _generate_story_json(data: CreateStoryInput) -> dict:
    chat = LlmChat(
        api_key=API_KEY,
        session_id=f"story-{uuid.uuid4()}",
        system_message=CONTENT_POLICY,
    ).with_model("anthropic", "claude-sonnet-4-6")

    reply = await chat.send_message(UserMessage(text=_build_prompt(data)))
    text = reply.strip()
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


async def _generate_image(prompt: str, art_style: str) -> str:
    full_prompt = (
        f"{art_style} children's storybook illustration. {prompt}. "
        "Warm, wholesome, reverent Christian family art, soft natural lighting, "
        "gentle earthy palette. Absolutely no text, letters, or words in the image."
    )
    try:
        async with IMAGE_CONCURRENCY:
            chat = LlmChat(
                api_key=API_KEY,
                session_id=f"img-{uuid.uuid4()}",
                system_message="You are an illustrator that creates wholesome storybook art.",
            ).with_model("gemini", "gemini-3.1-flash-image-preview").with_params(
                modalities=["image", "text"]
            )
            _, images = await chat.send_message_multimodal_response(
                UserMessage(text=full_prompt)
            )
        if images:
            img = images[0]
            return _compress(img["mime_type"], img["data"])
    except Exception as exc:  # noqa: BLE001
        print(f"[image_gen] failed: {str(exc)[:120]}")
    return ""


async def generate_storybook(data: CreateStoryInput) -> dict:
    story = await _generate_story_json(data)

    if not story.get("allowed", True):
        raise RefusalError(
            story.get("refusal_message")
            or "This request can't be fulfilled. Try a wholesome, uplifting theme instead."
        )

    pages = story.get("pages", [])[: data.page_count]
    art_style = data.art_style or "Soft Watercolor"

    image_tasks = [_generate_image(story.get("cover_illustration_prompt", story.get("title", "")), art_style)]
    for p in pages:
        image_tasks.append(_generate_image(p.get("illustration_prompt", ""), art_style))

    images = await asyncio.gather(*image_tasks)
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
        "pages": built_pages,
        "custom_prayer": story.get("custom_prayer", "") if data.custom_prayer_request.strip() else "",
        "closing_blessing": story.get("closing_blessing", ""),
    }
