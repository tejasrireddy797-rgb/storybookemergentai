import io
from types import SimpleNamespace

import pytest
from PIL import Image

import pdf_service


def test_digital_body_uses_readable_sans_serif():
    assert pdf_service.BODY.fontName == "Helvetica"
    assert pdf_service.BODY.fontSize == 12
    assert pdf_service.BODY.leading == 18


def test_print_body_preserves_13_point_size_and_19_point_leading(monkeypatch):
    styles = []
    original = pdf_service._fit_paragraph

    def capture(text, style, max_w, max_h, min_size=9):
        paragraph, height = original(text, style, max_w, max_h, min_size)
        styles.append(paragraph.style)
        assert paragraph.getPlainText() == text
        return paragraph, height

    monkeypatch.setattr(pdf_service, "_fit_paragraph", capture)
    spec = SimpleNamespace(
        page_count=20, interior_size=(630, 630), interior_bleed=9, safe_margin=36,
    )
    text = " ".join(["kindness"] * 50)
    result = pdf_service.build_print_interior_pdf(
        {"pages": [{"text": text}] * 18}, spec,
    )
    assert result.startswith(b"%PDF")
    # 18 story pages at 13pt; title/closing leaves use their own style
    body_styles = [s for s in styles if s.fontName == pdf_service.PRINT_FONT and s.fontSize == 13]
    assert len(body_styles) == 18
    assert all(style.leading == 19 for style in body_styles)


@pytest.mark.parametrize("with_photos", [False, True])
def test_print_covers_include_approved_dedication_and_blessing(monkeypatch, with_photos):
    spec = SimpleNamespace(
        cover_size=(1350, 720), cover_bleed=54, safe_margin=36,
        panel_width=612, panel_height=612, front_panel_x=684, back_panel_x=54,
    )
    drawn = {}
    original = pdf_service.Paragraph.drawOn

    def capture(paragraph, canvas, x, y, _sW=0):
        drawn[paragraph.getPlainText()] = (x, y, paragraph.width, paragraph.height)
        return original(paragraph, canvas, x, y, _sW)

    monkeypatch.setattr(pdf_service.Paragraph, "drawOn", capture)
    dedication = "With love and gratitude for every kindness you share. " * 5
    blessing = "May hope and joy guide your steps today and always. " * 5
    wishes = "Happy birthday! May this celebration bring wonderful memories. " * 4
    photo = b""
    if with_photos:
        buffer = io.BytesIO()
        Image.new("RGB", (100, 100), "blue").save(buffer, format="JPEG")
        photo = buffer.getvalue()
    result = pdf_service.build_print_cover_pdf(
        {"recipient_name": "Grace", "dedication": dedication,
         "back_cover_message": wishes, "closing_blessing": blessing},
        spec, photo, photo,
    )
    assert result.startswith(b"%PDF")
    assert {"Grace", dedication.strip(), wishes.strip(), blessing.strip()} <= drawn.keys()
    for text, (x, y, width, height) in drawn.items():
        panel_x = spec.front_panel_x if text in ("Grace", dedication.strip()) else spec.back_panel_x
        assert x >= panel_x + spec.safe_margin
        assert x + width <= panel_x + spec.panel_width - spec.safe_margin + 0.01
        assert y >= spec.cover_bleed + spec.safe_margin
        assert y + height <= spec.cover_bleed + spec.panel_height - spec.safe_margin
