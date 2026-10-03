from types import SimpleNamespace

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
        {"pages": [{"text": text}] * 20}, spec,
    )
    assert result.startswith(b"%PDF")
    assert len(styles) == 20
    assert all(style.fontName == pdf_service.PRINT_FONT for style in styles)
    assert all(style.fontSize == 13 and style.leading == 19 for style in styles)
