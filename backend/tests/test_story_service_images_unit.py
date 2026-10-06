import asyncio
import base64
from types import SimpleNamespace

import pytest

import story_service


_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO7Z8ZkAAAAASUVORK5CYII="


class _FakeImages:
    def __init__(self, generate_responses=None, edit_responses=None, generate_errors=None, edit_errors=None):
        self.generate_responses = list(generate_responses or [])
        self.edit_responses = list(edit_responses or [])
        self.generate_errors = list(generate_errors or [])
        self.edit_errors = list(edit_errors or [])
        self.generate_calls = []
        self.edit_calls = []

    async def generate(self, **kwargs):
        self.generate_calls.append(kwargs)
        if self.generate_errors:
            raise self.generate_errors.pop(0)
        return self.generate_responses.pop(0)

    async def edit(self, **kwargs):
        self.edit_calls.append(kwargs)
        if self.edit_errors:
            raise self.edit_errors.pop(0)
        return self.edit_responses.pop(0)


class _FakeClient:
    def __init__(self, images):
        self.images = images


def test_openai_image_uses_b64_response_format_and_returns_data_url(monkeypatch):
    images = _FakeImages(
        generate_responses=[SimpleNamespace(data=[SimpleNamespace(b64_json=_PNG_B64, url=None)])]
    )
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    out = asyncio.run(story_service._openai_image("gentle watercolor", None))

    assert out.startswith("data:image/jpeg;base64,")
    assert images.generate_calls[0]["model"] == story_service.OPENAI_IMAGE_MODEL
    assert images.generate_calls[0]["quality"] == "auto"
    assert images.generate_calls[0]["response_format"] == "b64_json"
    assert images.edit_calls == []


def test_openai_image_with_one_reference_uses_edit_endpoint(monkeypatch):
    images = _FakeImages(
        edit_responses=[SimpleNamespace(data=[SimpleNamespace(b64_json=_PNG_B64, url=None)])]
    )
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    out = asyncio.run(story_service._openai_image("gentle watercolor", [_PNG_B64]))

    assert out.startswith("data:image/jpeg;base64,")
    assert images.generate_calls == []
    assert images.edit_calls[0]["input_fidelity"] == "high"
    assert images.edit_calls[0]["quality"] == "high"
    assert images.edit_calls[0]["response_format"] == "b64_json"
    ref = images.edit_calls[0]["image"][0]
    assert ref.name == "reference-1.png"
    assert ref.getvalue() == base64.b64decode(_PNG_B64)


def test_openai_image_with_multiple_references_keeps_order(monkeypatch):
    images = _FakeImages(
        edit_responses=[SimpleNamespace(data=[SimpleNamespace(b64_json=_PNG_B64, url=None)])]
    )
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))
    refs = [_PNG_B64, _PNG_B64]

    out = asyncio.run(story_service._openai_image("gentle watercolor", refs))

    assert out.startswith("data:image/jpeg;base64,")
    assert images.generate_calls == []
    assert [img.name for img in images.edit_calls[0]["image"]] == ["reference-1.png", "reference-2.png"]


def test_openai_image_falls_back_to_fetch_url_payload(monkeypatch):
    images = _FakeImages(
        generate_responses=[SimpleNamespace(data=[SimpleNamespace(b64_json=None, url="https://img.example/1.png")])]
    )
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    calls = {}

    class _Resp:
        headers = {"content-type": "image/png"}
        content = base64.b64decode(_PNG_B64)

        def raise_for_status(self):
            return None

        def iter_content(self, _size):
            yield self.content

        def close(self):
            pass

    def _fake_get(url, timeout, stream):
        assert stream is True
        calls["url"] = url
        calls["timeout"] = timeout
        return _Resp()

    monkeypatch.setattr(story_service.requests, "get", _fake_get)

    out = asyncio.run(story_service._openai_image("gentle watercolor", None))

    assert out.startswith("data:image/jpeg;base64,")
    assert calls == {"url": "https://img.example/1.png", "timeout": 60}
    assert images.generate_calls[0]["model"] == story_service.OPENAI_IMAGE_MODEL
    assert images.generate_calls[0]["quality"] == "auto"


@pytest.mark.parametrize(
    "response, expected_log",
    [
        (SimpleNamespace(data=[]), "returned no image data"),
        (SimpleNamespace(data=[SimpleNamespace(b64_json="not-base64", url=None)]), "invalid base64 image payload"),
    ],
)
def test_openai_image_handles_empty_or_invalid_payload(monkeypatch, caplog, response, expected_log):
    images = _FakeImages(generate_responses=[response])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    caplog.set_level("WARNING")
    out = asyncio.run(story_service._openai_image("gentle watercolor", None))

    assert out == ""
    assert expected_log in caplog.text


def test_openai_image_logs_and_returns_empty_on_generation_exceptions(monkeypatch, caplog):
    images = _FakeImages(generate_errors=[RuntimeError("first failure"), RuntimeError("second failure")])
    monkeypatch.setattr(story_service, "_openai_client", lambda: _FakeClient(images))

    caplog.set_level("WARNING")
    out = asyncio.run(story_service._openai_image("very secret prompt text", None))

    assert out == ""
    assert "openai image generation failed" in caplog.text
    assert "very secret prompt text" not in caplog.text


def test_generate_image_prompt_labels_all_reference_images(monkeypatch):
    captured = {}

    async def _fake_openai_image(full_prompt, refs):
        captured["prompt"] = full_prompt
        captured["refs"] = refs
        return "data:image/jpeg;base64,ok"

    monkeypatch.setattr(story_service, "_openai_image", _fake_openai_image)
    refs = [_PNG_B64, _PNG_B64]

    out = asyncio.run(
        story_service._generate_image(
            "A family scene",
            "Soft Watercolor",
            refs=refs,
            photo_notes="Image 1 child; Image 2 mother",
            photo_metadata=[
                {"person_name": "Akshadha", "role": "child", "description": "curly hair"},
                {"person_name": "Priya", "role": "mother", "description": ""},
            ],
        )
    )

    assert out.startswith("data:image/jpeg;base64,")
    assert captured["refs"] == refs
    assert "Image 1, Image 2" in captured["prompt"]
    assert "Image 1: Akshadha — child. curly hair." in captured["prompt"]
    assert "Image 2: Priya — mother." in captured["prompt"]
    assert "include every uploaded person" in captured["prompt"]
    assert "Never merge two labeled people into one character" in captured["prompt"]
    assert "face shape, hair, skin tone, age, and distinguishing features" in captured["prompt"]


def test_reference_identity_mapping_falls_back_to_photo_notes():
    mapping = story_service._reference_identity_mapping([], "Image 1: child. Image 2: mother.", 2)
    assert mapping == "Image 1: child. Image 2: mother."


def test_reference_identity_mapping_uses_metadata_order():
    mapping = story_service._reference_identity_mapping(
        [
            {"person_name": "Akshadha", "role": "child", "description": ""},
            {"person_name": "Priya", "role": "mother", "description": "short hair"},
        ],
        "",
        2,
    )
    assert "Image 1: Akshadha — child." in mapping
    assert "Image 2: Priya — mother. short hair." in mapping
