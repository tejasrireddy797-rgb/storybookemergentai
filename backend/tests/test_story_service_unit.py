import asyncio
import logging
from types import SimpleNamespace

import pytest

import story_service
from models import CreateStoryInput


PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4////fwAJ+wP9KobjigAAAABJRU5ErkJggg=="
PNG_BYTES = story_service.base64.b64decode(PNG_B64)


class _FakeImages:
    def __init__(self, responses=None, exc=None):
        self._responses = list(responses or [])
        self._exc = exc
        self.calls = []

    async def generate(self, **kwargs):
        self.calls.append(kwargs)
        if self._exc:
            raise self._exc
        if self._responses:
            next_item = self._responses.pop(0)
            if isinstance(next_item, Exception):
                raise next_item
            return next_item
        return SimpleNamespace(data=[])


class _FakeClient:
    def __init__(self, images):
        self.images = images


def _input(page_count=5):
    return CreateStoryInput(
        recipient_name="Mia",
        occasion="Birthday Blessing",
        tradition="Non-denominational / Broadly Christian",
        values=["hope"],
        tone="Warm & Heartfelt",
        page_count=page_count,
        art_style="Soft Watercolor",
    )


def test_openai_image_returns_base64_data_url(monkeypatch):
    images = _FakeImages([
        SimpleNamespace(data=[SimpleNamespace(b64_json=PNG_B64, url="")]),
    ])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    out = asyncio.run(story_service._openai_image("prompt", None))

    assert out.startswith("data:image/")
    assert images.calls[0]["response_format"] == "b64_json"


def test_openai_image_falls_back_to_fetching_url(monkeypatch):
    images = _FakeImages([
        SimpleNamespace(data=[SimpleNamespace(b64_json="", url="https://example.test/image.png")]),
    ])
    seen = {}

    class _Response:
        headers = {"content-type": "image/png"}
        content = PNG_BYTES

        def raise_for_status(self):
            return None

        def close(self):
            return None

    async def _allow(*_args, **_kwargs):
        return None

    def _get(*args, **kwargs):
        seen["kwargs"] = kwargs
        return _Response()

    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))
    monkeypatch.setattr(story_service, "_validate_remote_image_url", _allow)
    monkeypatch.setattr(story_service, "_assert_response_peer_is_public", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(story_service.requests, "get", _get)

    out = asyncio.run(story_service._openai_image("prompt", None))

    assert out.startswith("data:image/")
    assert seen["kwargs"]["allow_redirects"] is False


def test_openai_image_retries_without_response_format_when_rejected(monkeypatch):
    class _ResponseFormatError(Exception):
        status_code = 400
        code = "invalid_request"

        def __str__(self):
            return "Unsupported parameter: response_format"

    images = _FakeImages([
        _ResponseFormatError(),
        SimpleNamespace(data=[SimpleNamespace(b64_json=PNG_B64, url="")]),
    ])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    out = asyncio.run(story_service._openai_image("prompt", None))

    assert out.startswith("data:image/")
    assert images.calls[0]["response_format"] == "b64_json"
    assert "response_format" not in images.calls[1]


def test_openai_image_returns_empty_and_logs_invalid_payload(monkeypatch, caplog):
    images = _FakeImages([
        SimpleNamespace(data=[SimpleNamespace(b64_json="", url="")]),
    ])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    with caplog.at_level(logging.WARNING):
        out = asyncio.run(story_service._openai_image("prompt", None))

    assert out == ""
    assert "no usable image data" in caplog.text


def test_fetch_image_data_url_rejects_local_targets(monkeypatch):
    monkeypatch.setattr(story_service.requests, "get", lambda *_args, **_kwargs: pytest.fail("requests.get should not be called"))

    with pytest.raises(ValueError):
        asyncio.run(story_service._fetch_image_data_url("http://127.0.0.1/image.png"))

    with pytest.raises(ValueError):
        asyncio.run(story_service._fetch_image_data_url("file:///tmp/image.png"))


def test_generate_image_logs_and_returns_empty_on_api_exception(monkeypatch, caplog):
    class _APIError(Exception):
        status_code = 401
        code = "invalid_api_key"

    async def _raise(*_args, **_kwargs):
        raise _APIError("invalid api key")

    monkeypatch.setattr(story_service, "_openai_image", _raise)

    with caplog.at_level(logging.WARNING):
        out = asyncio.run(story_service._generate_image("prompt", "Soft Watercolor"))

    assert out == ""
    assert "invalid_api_key" in caplog.text
    assert "openai failed" in caplog.text


def test_generate_storybook_populates_images(monkeypatch):
    async def _story(_data):
        return {
            "allowed": True,
            "title": "A Story",
            "subtitle": "Sub",
            "dedication": "Dedication",
            "cover_illustration_prompt": "cover prompt",
            "pages": [
                {"text": "Page 1", "illustration_prompt": "p1"},
                {"text": "Page 2", "illustration_prompt": "p2"},
                {"text": "Page 3", "illustration_prompt": "p3"},
                {"text": "Page 4", "illustration_prompt": "p4"},
                {"text": "Page 5", "illustration_prompt": "p5"},
            ],
            "closing_blessing": "Blessing",
        }

    generated = []

    async def _image(prompt, *_args, **_kwargs):
        value = f"data:image/jpeg;base64,{prompt}"
        generated.append(value)
        return value

    async def _review(_img):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_story_json", _story)
    monkeypatch.setattr(story_service, "_generate_image", _image)
    monkeypatch.setattr(story_service, "review_image", _review)

    book = asyncio.run(story_service.generate_storybook(_input()))

    assert book["cover_image"] == "data:image/jpeg;base64,cover prompt"
    assert [page["image_base64"] for page in book["pages"]] == generated[1:]


def test_regenerate_page_image_returns_generated_image_and_review(monkeypatch):
    async def _image(*_args, **_kwargs):
        return "data:image/jpeg;base64,regen"

    async def _review(_img):
        return {"ok": True, "issues": []}

    monkeypatch.setattr(story_service, "_generate_image", _image)
    monkeypatch.setattr(story_service, "review_image", _review)

    image, review = asyncio.run(story_service.regenerate_page_image({
        "title": "Book",
        "art_style": "Soft Watercolor",
        "photo_notes": "",
        "pages": [{"illustration_prompt": "page one"}],
    }, 1))

    assert image == "data:image/jpeg;base64,regen"
    assert review == {"ok": True, "issues": []}
