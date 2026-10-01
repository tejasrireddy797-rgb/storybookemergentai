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


def _assert_page_sized(text: str):
    words = story_service._count_words(text)
    assert story_service.MIN_PAGE_WORDS <= words <= story_service.MAX_PAGE_WORDS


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


def test_non_christian_prompt_excludes_bible_references():
    data = _input()
    data = data.model_copy(
        update={
            "tradition": "Non-Christian",
            "bible_verse": "For I know the plans I have for you",
            "bible_reference": "Jeremiah 29:11",
        }
    )

    prompt = story_service._build_prompt(data)

    assert "Do not mention Christianity" in prompt
    assert "Jeremiah 29:11" not in prompt
    assert "For I know the plans" not in prompt
    assert "Never invent, merge, or add an unlabeled family member" in prompt


def test_image_prompt_requires_labeled_people_without_extra_family_members(monkeypatch):
    captured = {}

    async def _fake_image(prompt, _refs):
        captured["prompt"] = prompt
        return "image"

    monkeypatch.setattr(story_service, "_openai_image", _fake_image)
    asyncio.run(
        story_service._generate_image(
            "A family celebrates together",
            "Soft Watercolor",
            refs=["image-one", "image-two"],
            photo_metadata=[
                {"person_name": "Grace", "role": "mother"},
                {"person_name": "Leo", "role": "child"},
            ],
        )
    )

    assert "Grace" in captured["prompt"]
    assert "Leo" in captured["prompt"]
    assert "Only include people explicitly named" in captured["prompt"]
    assert "extra unlabeled people" in captured["prompt"]


def test_generate_storybook_normalizes_exact_page_count_and_text(monkeypatch):
    captured_prompts = []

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

    async def _fake_image(_prompt, _art_style, _refs, _photo_notes, _photo_metadata):
        captured_prompts.append(_prompt)
        return "data:image/jpeg;base64," + PNG_1X1_B64

    async def _fake_review(_data_url):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", _fake_story_json)
    monkeypatch.setattr(story_service, "_generate_image", _fake_image)
    monkeypatch.setattr(story_service, "review_image", _fake_review)

    book = asyncio.run(story_service.generate_storybook(_input(page_count=5)))

    assert len(book["pages"]) == 5
    assert [p["page_number"] for p in book["pages"]] == [1, 2, 3, 4, 5]
    for page in book["pages"]:
        _assert_page_sized(page["text"])
        assert page["text"] in page["illustration_prompt"]
    assert all(p["illustration_prompt"] for p in book["pages"])
    assert captured_prompts[1:] == [p["illustration_prompt"] for p in book["pages"]]
    assert book["cover_image"].startswith("data:image/jpeg;base64,")


def test_normalize_story_pages_trims_overlong_page_to_sentence_break():
    text = (
        "Grace welcomed her family into a bright afternoon filled with prayer, music, and grateful laughter. "
        "She listened carefully to each story, offered warm encouragement, and noticed how every small kindness "
        "made the room feel calmer and more joyful. Together they thanked God for faithful love, shared a simple meal, "
        "and stepped into the evening with peaceful hearts ready for the next blessing. Before everyone said goodnight, "
        "Grace wrote down the day’s mercies, hugged each family member, and promised to carry that comfort into tomorrow."
    )

    pages = story_service._normalize_story_pages(
        {"pages": [{"text": text, "illustration_prompt": "Scene"}]},
        _input(page_count=5),
    )

    assert len(pages) == 5
    for page in pages:
        _assert_page_sized(page["text"])
    assert pages[0]["text"] in pages[0]["illustration_prompt"]
    assert pages[0]["text"].endswith((".", "!", "?"))
    assert "promised to carry that comfort into tomorrow." not in pages[0]["text"]


def test_generate_storybook_regenerates_flagged_image(monkeypatch):
    async def _fake_story_json(_data):
        long_text = (
            "Grace walked with family through a gentle day of prayer, gratitude, and caring service, finding hope in each conversation "
            "and offering kindness that brightened every heart they met. Together they celebrated small blessings, remembered God's "
            "steady care, welcomed each neighbor warmly, and trusted Him for every step still waiting ahead."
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

    async def _fake_image(_prompt, _art_style, _refs, _photo_notes, _photo_metadata):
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
    for page in book["pages"]:
        _assert_page_sized(page["text"])


def test_generate_storybook_flags_missing_generated_images(monkeypatch):
    async def _fake_story_json(_data):
        long_text = (
            "Grace walked with family through a gentle day of prayer, gratitude, and caring service, finding hope in each conversation "
            "and offering kindness that brightened every heart they met. Together they celebrated small blessings, remembered God's "
            "steady care, welcomed each neighbor warmly, and trusted Him for every step still waiting ahead."
        )
        return {
            "allowed": True,
            "title": "A Story for Grace",
            "subtitle": "A gentle subtitle",
            "dedication": "For Grace",
            "cover_illustration_prompt": "Cover prompt",
            "pages": [{"text": long_text, "illustration_prompt": f"Prompt {i}"} for i in range(1, 6)],
            "custom_prayer": "",
            "closing_blessing": "Blessings",
        }

    generated = {"count": 0}

    async def _fake_image(_prompt, _art_style, _refs, _photo_notes, _photo_metadata):
        generated["count"] += 1
        if generated["count"] in {1, 3}:
            return ""
        return f"data:image/jpeg;base64,image{generated['count']}"

    async def _fake_review(_data_url):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", _fake_story_json)
    monkeypatch.setattr(story_service, "_generate_image", _fake_image)
    monkeypatch.setattr(story_service, "review_image", _fake_review)

    book = asyncio.run(story_service.generate_storybook(_input(page_count=5)))

    assert book["needs_review"] is True
    assert any(flag["page"] == 0 and flag["resolved"] is False for flag in book["review_flags"])
    assert any(flag["page"] == 2 and flag["resolved"] is False for flag in book["review_flags"])
