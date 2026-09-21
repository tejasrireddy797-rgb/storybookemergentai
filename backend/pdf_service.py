import base64
import hashlib
import io
import zipfile

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm, inch
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer

INK = HexColor("#2D2A26")
INK2 = HexColor("#5C5853")
SAGE = HexColor("#7C8B72")
SAND = HexColor("#968166")

TITLE = ParagraphStyle("t", fontName="Times-Bold", fontSize=30, leading=36, alignment=TA_CENTER, textColor=INK)
SUB = ParagraphStyle("s", fontName="Times-Italic", fontSize=16, leading=22, alignment=TA_CENTER, textColor=INK2)
LABEL = ParagraphStyle("l", fontName="Helvetica", fontSize=9, leading=12, alignment=TA_CENTER, textColor=SAGE)
BODY = ParagraphStyle("b", fontName="Times-Roman", fontSize=15, leading=24, textColor=INK)
BODY_C = ParagraphStyle("bc", parent=BODY, alignment=TA_CENTER)
QUOTE = ParagraphStyle("q", fontName="Times-Italic", fontSize=16, leading=25, alignment=TA_CENTER, textColor=INK)
FOOT = ParagraphStyle("f", fontName="Helvetica", fontSize=8, textColor=INK2, alignment=TA_CENTER)

# Match the 8" x 8" Hardcover Photo Book product used by Printful.
PRINT_PAGE_SIZE = (8 * inch, 8 * inch)


def _decode(data_url: str) -> bytes:
    if not data_url or "," not in data_url:
        return b""
    return base64.b64decode(data_url.split(",", 1)[1])


def _img(data_url: str, max_w: float, max_h: float):
    raw = _decode(data_url)
    if not raw:
        return None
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


def build_pdf(book: dict) -> bytes:
    buf = io.BytesIO()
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
    return buf.getvalue()


def build_zip(book: dict, pdf_bytes: bytes) -> bytes:
    buf = io.BytesIO()
    lines = [book.get("title", ""), book.get("subtitle", ""), "", book.get("dedication", ""), ""]
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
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
    return buf.getvalue()


def pdf_md5sum(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()  # noqa: S324


def build_print_interior_pdf(book: dict, page_count: int) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=PRINT_PAGE_SIZE,
        leftMargin=0.35 * inch,
        rightMargin=0.35 * inch,
        topMargin=0.35 * inch,
        bottomMargin=0.35 * inch,
        title=book.get("title", "Storybook Interior"),
        author="Stories We Wrote",
    )
    w = PRINT_PAGE_SIZE[0] - 0.7 * inch
    h = PRINT_PAGE_SIZE[1] - 1.2 * inch
    story = []
    pages = list(book.get("pages", []))[:page_count]

    for idx in range(page_count):
        page = pages[idx] if idx < len(pages) else {"text": "", "image_base64": ""}
        img = _img(page.get("image_base64", ""), w, h * 0.62)
        if img:
            story.append(img)
            story.append(Spacer(1, 14))
        story.append(Paragraph(_esc(page.get("text", "")), BODY))
        if idx < page_count - 1:
            story.append(PageBreak())

    doc.build(story)
    return buf.getvalue()


def build_print_cover_pdf(book: dict, width_pt: float = 17.89 * 72, height_pt: float = 9.5 * 72) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width_pt, height_pt))
    c.setTitle(book.get("title", "Storybook Cover"))
    c.setAuthor("Stories We Wrote")

    margin = 18
    front_x = width_pt * 0.55
    back_x = margin
    content_w = (width_pt * 0.45) - (margin * 2)

    c.setFillColor(INK)
    c.setFont("Times-Bold", 24)
    c.drawString(front_x, height_pt - 64, (book.get("title") or "")[:70])
    c.setFont("Times-Italic", 14)
    c.drawString(front_x, height_pt - 88, (book.get("subtitle") or "")[:90])

    c.setFont("Helvetica", 11)
    c.drawString(back_x, height_pt - 48, "Back Cover")
    text = c.beginText(back_x, height_pt - 72)
    text.setFont("Times-Roman", 12)
    text.setLeading(15)
    body = (book.get("closing_blessing") or book.get("occasion") or "").strip()
    for line in body.splitlines()[:18]:
        text.textLine(line[:110])
    c.drawText(text)

    c.setStrokeColor(SAND)
    c.line(width_pt / 2, margin, width_pt / 2, height_pt - margin)
    c.showPage()
    c.save()
    return buf.getvalue()
