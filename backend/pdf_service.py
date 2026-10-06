import base64
import hashlib
import io
from pathlib import Path
import shutil
import uuid
import zipfile

from PIL import Image as PILImage, ImageOps
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer
from image_assets import checked_image, decode_image


def output_directory():
    root = Path(__file__).resolve().parent / ".runtime"
    root.mkdir(exist_ok=True, mode=0o700)
    path = root / uuid.uuid4().hex
    path.mkdir(mode=0o700)
    return path


def remove_output(path):
    shutil.rmtree(path, ignore_errors=True)

INK = HexColor("#2D2A26")
INK2 = HexColor("#5C5853")
SAGE = HexColor("#7C8B72")
SAND = HexColor("#968166")

TITLE = ParagraphStyle("t", fontName="Times-Bold", fontSize=30, leading=36, alignment=TA_CENTER, textColor=INK)
SUB = ParagraphStyle("s", fontName="Times-Italic", fontSize=16, leading=22, alignment=TA_CENTER, textColor=INK2)
LABEL = ParagraphStyle("l", fontName="Helvetica", fontSize=9, leading=12, alignment=TA_CENTER, textColor=SAGE)
BODY = ParagraphStyle("b", fontName="Helvetica", fontSize=12, leading=18, textColor=INK)
BODY_C = ParagraphStyle("bc", parent=BODY, alignment=TA_CENTER)
QUOTE = ParagraphStyle("q", fontName="Times-Italic", fontSize=16, leading=25, alignment=TA_CENTER, textColor=INK)
FOOT = ParagraphStyle("f", fontName="Helvetica", fontSize=8, textColor=INK2, alignment=TA_CENTER)


def _decode(data_url: str) -> bytes:
    if not data_url:
        return b""
    if data_url.startswith("file:"):
        return Path(data_url[5:]).read_bytes()
    return decode_image(data_url)


def _img(data_url: str, max_w: float, max_h: float):
    if data_url.startswith("file:"):
        img = Image(data_url[5:], lazy=2)
        ratio = min(max_w / img.imageWidth, max_h / img.imageHeight)
        img.drawWidth, img.drawHeight = img.imageWidth * ratio, img.imageHeight * ratio
        return img
    raw = _decode(data_url)
    if not raw:
        return None
    with checked_image(raw):
        pass
    img = Image(io.BytesIO(raw))
    ratio = min(max_w / img.imageWidth, max_h / img.imageHeight)
    img.drawWidth, img.drawHeight = img.imageWidth * ratio, img.imageHeight * ratio
    return img


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(INK2)
    canvas.drawCentredString(letter[0] / 2, 0.5 * inch, "Stories We Wrote  ·  a personalized Christian storybook")
    canvas.restoreState()


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_pdf(book: dict, output_path=None) -> bytes:
    buf = str(output_path) if output_path else io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.9 * inch, rightMargin=0.9 * inch,
                            topMargin=0.8 * inch, bottomMargin=0.9 * inch,
                            title=book.get("title", "Storybook"), author="Stories We Wrote")
    w = letter[0] - 1.8 * inch
    story = []

    story.append(Paragraph(_esc(book.get("occasion", "")).upper(), LABEL))
    story.append(Spacer(1, 10))
    story.append(Paragraph(_esc(book.get("title", "")), TITLE))
    if book.get("subtitle"):
        story.append(Spacer(1, 8))
        story.append(Paragraph(_esc(book["subtitle"]), SUB))
    story.append(Spacer(1, 18))
    cover = _img(book.get("cover_image", ""), w, 5.6 * inch)
    if cover:
        story.append(cover)
    if book.get("dedication"):
        story.append(Spacer(1, 18))
        story.append(Paragraph(_esc(book["dedication"]), BODY_C))
    story.append(PageBreak())

    for p in book.get("pages", []):
        img = _img(p.get("image_base64", ""), w, 5.4 * inch)
        if img:
            story.append(img)
            story.append(Spacer(1, 20))
        story.append(Paragraph(f"<font color='#968166' size='11'>— {p.get('page_number', '')} —</font>", BODY_C))
        story.append(Spacer(1, 10))
        story.append(Paragraph(_esc(p.get("text", "")), BODY))
        story.append(PageBreak())

    if book.get("custom_prayer"):
        story.append(Spacer(1, 1.2 * inch))
        story.append(Paragraph("A PRAYER FOR " + _esc(book.get("recipient_name", "")).upper(), LABEL))
        story.append(Spacer(1, 16))
        story.append(Paragraph(_esc(book["custom_prayer"]), QUOTE))
        story.append(PageBreak())

    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph("A CLOSING BLESSING", LABEL))
    story.append(Spacer(1, 16))
    if book.get("closing_blessing"):
        story.append(Paragraph(_esc(book["closing_blessing"]), QUOTE))
    if book.get("bible_verse"):
        story.append(Spacer(1, 30))
        story.append(Paragraph("&ldquo;" + _esc(book["bible_verse"]) + "&rdquo;", BODY_C))
        if book.get("bible_reference"):
            story.append(Spacer(1, 6))
            story.append(Paragraph(_esc(book["bible_reference"]).upper(), LABEL))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return b"" if output_path else buf.getvalue()


def build_zip(book: dict, pdf_bytes: bytes, output_path=None) -> bytes:
    buf = str(output_path) if output_path else io.BytesIO()
    lines = [book.get("title", ""), book.get("subtitle", ""), "", book.get("dedication", ""), ""]
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        if isinstance(pdf_bytes, (str, Path)):
            z.write(pdf_bytes, "storybook.pdf")
        else:
            z.writestr("storybook.pdf", pdf_bytes)
        cover = _decode(book.get("cover_image", ""))
        if cover:
            z.writestr("images/00-cover.jpg", cover)
        for p in book.get("pages", []):
            raw = _decode(p.get("image_base64", ""))
            if raw:
                z.writestr(f"images/{p['page_number']:02d}-page.jpg", raw)
            lines.append(f"Page {p['page_number']}\n{p.get('text', '')}\n")
        if book.get("custom_prayer"):
            lines += ["A Prayer", book["custom_prayer"], ""]
        lines += ["Closing Blessing", book.get("closing_blessing", "")]
        if book.get("bible_verse"):
            lines += ["", f'"{book["bible_verse"]}"', book.get("bible_reference", "")]
        z.writestr("story.txt", "\n".join(lines))
    return b"" if output_path else buf.getvalue()


def build_download_files(book, directory, zipped=False):
    local = dict(book)
    local["pages"] = [dict(p) for p in book.get("pages", [])]
    # ReportLab flowables reference filenames instead of retaining every JPEG buffer.
    entries = [(local, "cover_image", "cover"), (local, "back_cover_image", "back")]
    entries += [(p, "image_base64", str(i)) for i, p in enumerate(local["pages"])]
    for entry, field, name in entries:
        raw = _decode(entry.get(field, ""))
        if raw:
            with checked_image(raw):
                pass
            filename = directory / f"{name}.jpg"
            filename.write_bytes(raw)
            entry[field] = f"file:{filename}"
    pdf = directory / "storybook.pdf"
    build_pdf(local, pdf)
    if zipped:
        archive = directory / "storybook.zip"
        build_zip(local, pdf, archive)
        return archive
    return pdf


def pdf_md5sum(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()  # noqa: S324


_PRINT_FONTS_REGISTERED = False
PRINT_FONT = "SWW-Sans"
PRINT_FONT_BOLD = "SWW-Sans-Bold"
PRINT_FONT_ITALIC = "SWW-Sans-Italic"
PAPER = HexColor("#FBF8F3")
COVER_BG = HexColor("#F3EDE3")


def _register_print_fonts() -> None:
    """Embed TrueType fonts (bundled with reportlab) so print PDFs are press-ready."""
    global _PRINT_FONTS_REGISTERED
    if _PRINT_FONTS_REGISTERED:
        return
    for name, filename in ((PRINT_FONT, "Vera.ttf"), (PRINT_FONT_BOLD, "VeraBd.ttf"), (PRINT_FONT_ITALIC, "VeraIt.ttf")):
        pdfmetrics.registerFont(TTFont(name, filename))
    _PRINT_FONTS_REGISTERED = True


def _pil_image(raw: bytes):
    if not raw:
        return None
    try:
        with checked_image(raw) as source:
            return ImageOps.exif_transpose(source).convert("RGB")
    except Exception:  # noqa: BLE001
        return None


def _crop_to_fill(img, box_w: float, box_h: float):
    """Center-crop an image to the box aspect ratio so it fills the box without distortion."""
    target = box_w / box_h
    w, h = img.size
    if w / h > target:
        new_w = max(1, int(round(h * target)))
        left = (w - new_w) // 2
        return img.crop((left, 0, left + new_w, h))
    new_h = max(1, int(round(w / target)))
    top = (h - new_h) // 2
    return img.crop((0, top, w, top + new_h))


def _draw_fill(c, img, x: float, y: float, w: float, h: float) -> None:
    with _crop_to_fill(img, w, h) as cropped:
        c.drawImage(ImageReader(cropped), x, y, w, h)


def _draw_contain(c, img, x: float, y: float, w: float, h: float) -> None:
    iw, ih = img.size
    ratio = min(w / iw, h / ih)
    dw, dh = iw * ratio, ih * ratio
    c.drawImage(ImageReader(img), x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)


def _fit_paragraph(text: str, style: ParagraphStyle, max_w: float, max_h: float, min_size: float = 9):
    """Shrink the font until the paragraph fits inside the box; never overflows onto another page."""
    size = style.fontSize
    while True:
        st = ParagraphStyle(f"{style.name}-{size}", parent=style, fontSize=size,
                            leading=style.leading * size / style.fontSize)
        para = Paragraph(_esc(text), st)
        _, h = para.wrap(max_w, max_h)
        if h <= max_h:
            return para, h
        if size <= min_size:
            break
        size -= 0.5
    words = text.split()
    while len(words) > 1:
        words = words[:-1]
        para = Paragraph(_esc(" ".join(words).rstrip(",;:") + "…"), st)
        _, h = para.wrap(max_w, max_h)
        if h <= max_h:
            return para, h
    return para, h


def _fit_font_size(text: str, font: str, max_w: float, start: float, min_size: float) -> float:
    size = start
    while size > min_size and pdfmetrics.stringWidth(text, font, size) > max_w:
        size -= 1
    return size


def build_print_interior_pdf(book: dict, spec, output_path=None) -> bytes:
    """Guts PDF: exactly spec.page_count story pages at the SKU template page size."""
    _register_print_fonts()
    buf = str(output_path) if output_path else io.BytesIO()
    width, height = spec.interior_size
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setTitle(book.get("title", "Storybook Interior"))
    c.setAuthor("Stories We Wrote")
    inset = spec.interior_bleed + spec.safe_margin
    safe_w = width - 2 * inset
    safe_h = height - 2 * inset
    body = ParagraphStyle("print-body", fontName=PRINT_FONT, fontSize=13, leading=19, textColor=INK)
    pages = list(book.get("pages") or [])[: spec.page_count]

    for idx in range(spec.page_count):
        page = pages[idx] if idx < len(pages) else {}
        c.setFillColor(PAPER)
        c.rect(0, 0, width, height, stroke=0, fill=1)
        folio_h = 18
        image_h = safe_h * 0.58
        img = _pil_image(_decode(page.get("image_base64", "")))
        if img:
            _draw_contain(c, img, inset, height - inset - image_h, safe_w, image_h)
            img.close()
        text = (page.get("text") or "").strip()
        if text:
            text_top = height - inset - (image_h + 14 if img else 0)
            avail_h = text_top - inset - folio_h
            para, para_h = _fit_paragraph(text, body, safe_w, avail_h)
            para.drawOn(c, inset, text_top - para_h)
        c.setFillColor(INK2)
        c.setFont(PRINT_FONT, 9)
        c.drawCentredString(width / 2, inset, str(idx + 1))
        c.showPage()

    if c.getPageNumber() - 1 != spec.page_count:
        raise ValueError("interior PDF page count does not match the configured SKU")
    c.save()
    return b"" if output_path else buf.getvalue()


def back_cover_message(book: dict) -> str:
    message = " ".join((book.get("back_cover_message") or "").split())
    if message:
        return message
    blessing = " ".join((book.get("closing_blessing") or "").split())
    if blessing:
        return blessing
    occasion = (book.get("occasion") or "").strip()
    name = (book.get("recipient_name") or "").strip()
    if occasion and occasion.lower() != "other":
        return f"Happy {occasion}, {name}! With love, today and always." if name else f"Happy {occasion}! With love, today and always."
    return f"For {name}, with love, today and always." if name else "With love, today and always."


def build_print_cover_pdf(book: dict, spec, front_photo: bytes = b"", back_photo: bytes = b"", output_path=None) -> bytes:
    """Single-page wraparound cover: back panel | spine | front panel (+ bleed on outer edges).

    Front: the customer's photo with the recipient's name and dedication typeset on a
    legible band inside the safe area. Back: a photo, occasion wishes, and closing blessing.
    Falls back to the generated cover illustration when a photo is unavailable.
    """
    _register_print_fonts()
    buf = str(output_path) if output_path else io.BytesIO()
    width, height = spec.cover_size
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setTitle(book.get("title", "Storybook Cover"))
    c.setAuthor("Stories We Wrote")
    c.setFillColor(COVER_BG)
    c.rect(0, 0, width, height, stroke=0, fill=1)

    bleed, safe = spec.cover_bleed, spec.safe_margin
    panel_w, panel_h = spec.panel_width, spec.panel_height
    generated = _pil_image(_decode(book.get("cover_image", "")))
    front_img = _pil_image(front_photo) or generated
    back_img = _pil_image(back_photo) or _pil_image(front_photo) or generated

    # Front panel: photo extends into the right/top/bottom bleed.
    front_x = spec.front_panel_x
    if front_img:
        _draw_fill(c, front_img, front_x, 0, width - front_x, height)
    name = " ".join((book.get("recipient_name") or "").split())
    if name:
        safe_x = front_x + safe
        safe_w = panel_w - 2 * safe
        size = _fit_font_size(name, PRINT_FONT_BOLD, safe_w - 24, 54, 20)
        band_h = size * 1.2 + 28
        dedication = (book.get("dedication") or "").strip()
        dedication_para = None
        dedication_space = 0
        if dedication:
            dedication_style = ParagraphStyle("cover-dedication", fontName=PRINT_FONT,
                                              fontSize=12, leading=18, alignment=TA_CENTER, textColor=INK)
            dedication_para, dedication_h = _fit_paragraph(
                dedication, dedication_style, safe_w - 24,
                max(18, panel_h - 2 * safe - band_h - 16), min_size=10,
            )
            dedication_space = dedication_h + 16
        band_y = bleed + safe
        c.saveState()
        c.setFillColor(PAPER)
        c.setFillAlpha(0.9)
        c.roundRect(safe_x, band_y, safe_w, band_h + dedication_space, 10, stroke=0, fill=1)
        c.restoreState()
        style = ParagraphStyle("cover-name", fontName=PRINT_FONT_BOLD, fontSize=size, leading=size * 1.2,
                               alignment=TA_CENTER, textColor=INK)
        para, para_h = _fit_paragraph(name, style, safe_w - 24, band_h - 16, min_size=14)
        para.drawOn(c, safe_x + 12, band_y + dedication_space + (band_h - para_h) / 2)
        if dedication_para is not None:
            dedication_para.drawOn(c, safe_x + 12, band_y + 12)

    # Back panel: photo in the upper safe area, message below it.
    back_x = spec.back_panel_x + safe
    back_w = panel_w - 2 * safe
    top = bleed + panel_h - safe
    bottom = bleed + safe
    message_style = ParagraphStyle("cover-message", fontName=PRINT_FONT_ITALIC, fontSize=16, leading=23,
                                   alignment=TA_CENTER, textColor=INK)
    if back_img:
        photo_h = (top - bottom) * 0.58
        _draw_fill(c, back_img, back_x, top - photo_h, back_w, photo_h)
        text_top = top - photo_h - 18
    else:
        text_top = top
    avail_h = text_top - bottom
    message = back_cover_message(book)
    blessing = (book.get("closing_blessing") or "").strip()
    has_blessing = bool(blessing and blessing != message)
    message_h = (avail_h - 12) / 2 if has_blessing else avail_h
    para, para_h = _fit_paragraph(message, message_style, back_w, message_h, min_size=10)
    # Below the photo the message hangs from the top; without a photo it is vertically centered.
    para_y = text_top - para_h if back_img or has_blessing else bottom + (avail_h - para_h) / 2
    para.drawOn(c, back_x, para_y)
    if has_blessing:
        blessing_style = ParagraphStyle("cover-blessing", fontName=PRINT_FONT_ITALIC,
                                       fontSize=12, leading=18, alignment=TA_CENTER, textColor=INK)
        blessing_para, blessing_h = _fit_paragraph(blessing, blessing_style, back_w, message_h, min_size=10)
        blessing_para.drawOn(c, back_x, text_top - message_h - 12 - blessing_h)

    c.showPage()
    c.save()
    for image in (generated, front_img, back_img):
        if image:
            image.close()
    return b"" if output_path else buf.getvalue()
