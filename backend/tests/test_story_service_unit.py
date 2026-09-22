import asyncio
import base64

import story_service
from models import CreateStoryInput


PNG_1X1_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Zk8kAAAAASUVORK5CYII="


def _input(page_count=5):
    return CreateStoryInput(
        recipient_name="Grace",
        occasion="Birthday Blessing",
        tradition="Catholic",
        values=["kindness", "hope"],
        tone="Warm & Heartfelt",
        page_count=page_count,
        art_style="Soft Watercolor",
    )


def test_openai_image_uses_b64_json(monkeypatch):
    class _Images:
        async def generate(self, **_kwargs):
            return type("Resp", (), {"data": [type("Item", (), {"b64_json": PNG_1X1_B64})()]})()

    class _Client:
        images = _Images()

    monkeypatch.setattr(story_service, "_openai_client", lambda: _Client())

    result = asyncio.run(story_service._openai_image("cover prompt", None))

    assert result.startswith("data:image/jpeg;base64,")


def test_openai_image_uses_url_fallback(monkeypatch):
    requested = {}

    class _Images:
        async def generate(self, **_kwargs):
            return type("Resp", (), {"data": [type("Item", (), {"url": "https://cdn.example.test/image.png"})()]})()

    class _Client:
        images = _Images()

    class _Response:
        status_code = 200
        headers = {"content-type": "image/png"}
        content = base64.b64decode(PNG_1X1_B64)

        def raise_for_status(self):
            return None

    def _fake_get(url, timeout):
        requested["url"] = url
        requested["timeout"] = timeout
        return _Response()

    monkeypatch.setattr(story_service, "_openai_client", lambda: _Client())
    monkeypatch.setattr(story_service.requests, "get", _fake_get)

    result = asyncio.run(story_service._openai_image("page prompt", None))

    assert requested["url"] == "https://cdn.example.test/image.png"
    assert requested["timeout"] == 60
    assert result.startswith("data:image/")
    assert ";base64," in result


def test_openai_image_returns_empty_when_payload_invalid(monkeypatch):
    class _Images:
        async def generate(self, **_kwargs):
            return type("Resp", (), {"data": [type("Item", (), {})()]})()

    class _Client:
        images = _Images()

    monkeypatch.setattr(story_service, "_openai_client", lambda: _Client())

    result = asyncio.run(story_service._openai_image("prompt", None))

    assert result == ""


def test_openai_image_returns_empty_when_response_empty(monkeypatch):
    class _Images:
        async def generate(self, **_kwargs):
            return type("Resp", (), {"data": []})()

    class _Client:
        images = _Images()

    monkeypatch.setattr(story_service, "_openai_client", lambda: _Client())

    result = asyncio.run(story_service._openai_image("prompt", None))

    assert result == ""


def test_openai_image_rejects_non_http_url(monkeypatch):
    class _Images:
        async def generate(self, **_kwargs):
            return type("Resp", (), {"data": [type("Item", (), {"url": "file:///tmp/test.png"})()]})()

    class _Client:
        images = _Images()

    monkeypatch.setattr(story_service, "_openai_client", lambda: _Client())

    result = asyncio.run(story_service._openai_image("prompt", None))

    assert result == ""


def test_generate_storybook_normalizes_exact_page_count_and_text(monkeypatch):
    async def _fake_story_json(_data):
        return {
            "allowed": True,
            "title": "A Story for Grace",
            "subtitle": "A gentle subtitle",
            "dedication": "For Grace",
            "cover_illustration_prompt": "A happy cover",
            "pages": [
                {"text": "Grace smiled.", "illustration_prompt": "Short prompt"},
                {"text": "A tiny line only."},
            ],
            "custom_prayer": "",
            "closing_blessing": "Blessings",
        }

    async def _fake_image(_prompt, _art_style, _refs, _photo_notes):
        return "data:image/jpeg;base64," + PNG_1X1_B64

    async def _fake_review(_data_url):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", _fake_story_json)
    monkeypatch.setattr(story_service, "_generate_image", _fake_image)
    monkeypatch.setattr(story_service, "review_image", _fake_review)

    book = asyncio.run(story_service.generate_storybook(_input(page_count=5)))

    assert len(book["pages"]) == 5
    assert [p["page_number"] for p in book["pages"]] == [1, 2, 3, 4, 5]
    assert all(story_service._count_words(p["text"]) >= story_service.MIN_PAGE_WORDS for p in book["pages"])
    assert all(p["illustration_prompt"] for p in book["pages"])
    assert book["cover_image"].startswith("data:image/jpeg;base64,")


def test_generate_storybook_regenerates_flagged_image(monkeypatch):
    async def _fake_story_json(_data):
        long_text = (
            "Grace walked with family through a gentle day of prayer, gratitude, and caring service, "
            "finding hope in each conversation and offering kindness that brightened every heart they met. "
            "Together they celebrated small blessings and trusted God for each step."
        )
        pages = [{"text": long_text, "illustration_prompt": f"Prompt {i}"} for i in range(1, 6)]
        return {
            "allowed": True,
            "title": "A Story for Grace",
            "subtitle": "A gentle subtitle",
            "dedication": "For Grace",
            "cover_illustration_prompt": "Cover prompt",
            "pages": pages,
            "custom_prayer": "",
            "closing_blessing": "Blessings",
        }

    generated = {"count": 0}

    async def _fake_image(_prompt, _art_style, _refs, _photo_notes):
        generated["count"] += 1
        return f"data:image/jpeg;base64,image{generated['count']}"

    async def _fake_review(data_url):
        if data_url.endswith("image1"):
            return {"ok": False, "issues": ["symbol detected"]}
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", _fake_story_json)
    monkeypatch.setattr(story_service, "_generate_image", _fake_image)
    monkeypatch.setattr(story_service, "review_image", _fake_review)

    book = asyncio.run(story_service.generate_storybook(_input(page_count=5)))

    assert generated["count"] == 7  # cover + 5 pages + one regenerate
    assert book["review_flags"]
    assert book["review_flags"][0]["resolved"] is True
    assert book["cover_image"].endswith("image7")
