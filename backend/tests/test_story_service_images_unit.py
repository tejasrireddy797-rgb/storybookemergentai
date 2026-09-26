import asyncio
import base64
from types import SimpleNamespace

import pytest

import story_service


_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Z8ZkAAAAASUVORK5CYII="


class _FakeImages:
    def __init__(self, responses=None, errors=None):
        self.responses = list(responses or [])
        self.errors = list(errors or [])
        self.calls = []

    async def generate(self, **kwargs):
        self.calls.append(kwargs)
        if self.errors:
            raise self.errors.pop(0)
        return self.responses.pop(0)


class _FakeClient:
    def __init__(self, images):
        self.images = images


def test_openai_image_uses_b64_response_format_and_returns_data_url(monkeypatch):
    images = _FakeImages(
        responses=[SimpleNamespace(data=[SimpleNamespace(b64_json=_PNG_B64, url=None)])]
    )
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    out = asyncio.run(story_service._openai_image("gentle watercolor", None))

    assert out.startswith("data:image/jpeg;base64,")
    assert images.calls[0]["model"] == story_service.OPENAI_IMAGE_MODEL
    assert images.calls[0]["quality"] == "auto"
    assert images.calls[0]["response_format"] == "b64_json"


def test_openai_image_falls_back_to_fetch_url_payload(monkeypatch):
    images = _FakeImages(
        responses=[SimpleNamespace(data=[SimpleNamespace(b64_json=None, url="https://img.example/1.png")])]
    )
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    calls = {}

    class _Resp:
        headers = {"content-type": "image/png"}
        content = base64.b64decode(_PNG_B64)

        def raise_for_status(self):
            return None

    def _fake_get(url, timeout):
        calls["url"] = url
        calls["timeout"] = timeout
        return _Resp()

    monkeypatch.setattr(story_service.requests, "get", _fake_get)

    out = asyncio.run(story_service._openai_image("gentle watercolor", None))

    assert out.startswith("data:image/jpeg;base64,")
    assert calls == {"url": "https://img.example/1.png", "timeout": 60}
    assert images.calls[0]["model"] == story_service.OPENAI_IMAGE_MODEL
    assert images.calls[0]["quality"] == "auto"


@pytest.mark.parametrize(
    "response, expected_log",
    [
        (SimpleNamespace(data=[]), "returned no image data"),
        (SimpleNamespace(data=[SimpleNamespace(b64_json="not-base64", url=None)]), "invalid base64 image payload"),
    ],
)
def test_openai_image_handles_empty_or_invalid_payload(monkeypatch, caplog, response, expected_log):
    images = _FakeImages(responses=[response])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    caplog.set_level("WARNING")
    out = asyncio.run(story_service._openai_image("gentle watercolor", None))

    assert out == ""
    assert expected_log in caplog.text


def test_openai_image_logs_and_returns_empty_on_generation_exceptions(monkeypatch, caplog):
    images = _FakeImages(errors=[RuntimeError("first failure"), RuntimeError("second failure")])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    caplog.set_level("WARNING")
    out = asyncio.run(story_service._openai_image("very secret prompt text", None))

    assert out == ""
    assert "openai image generation failed" in caplog.text
    assert "very secret prompt text" not in caplog.text
