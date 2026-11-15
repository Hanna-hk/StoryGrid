from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, Image, KeepTogether, PageTemplate, Paragraph, Spacer

from app.exporters.context import RenderContext, contrast_text
from app.fonts import sans_font, serif_font

BLEED = 3 * mm
MARGIN = 18 * mm
HEADER_H = 18 * mm
MAX_IMAGE_H = 95 * mm
_font_state: dict[str, bool] = {}


def _register(name: str, path: str | None, fallback: str) -> tuple[str, bool]:
    if path is None:
        return fallback, False
    if name not in _font_state:
        try:
            pdfmetrics.registerFont(TTFont(name, path))
            _font_state[name] = True
        except Exception:
            _font_state[name] = False
    return (name, True) if _font_state[name] else (fallback, False)


def render_print(path: Path, ctx: RenderContext) -> dict:
    """Write a proof PDF with bleed and trim boxes plus a simulated PDF/X-4 preflight log."""
    story = ctx.story
    trim_w, trim_h = A4
    page_w, page_h = trim_w + 2 * BLEED, trim_h + 2 * BLEED
    primary, accent = HexColor(ctx.primary), HexColor(ctx.accent)
    on_primary = HexColor(contrast_text(ctx.primary))
    head_font, head_embedded = _register("HubSerif", serif_font(), "Times-Roman")
    body_font, body_embedded = _register("HubSans", sans_font(), "Helvetica")
    text_w = trim_w - 2 * MARGIN

    section_style = ParagraphStyle("section", fontName=body_font, fontSize=9, leading=12, textColor=accent, spaceAfter=6)
    headline_style = ParagraphStyle("headline", fontName=head_font, fontSize=30, leading=34, textColor=primary, spaceAfter=10)
    deck_style = ParagraphStyle("deck", fontName=body_font, fontSize=13, leading=18, textColor=HexColor("#3A3F4A"), spaceAfter=8)
    byline_style = ParagraphStyle("byline", fontName=body_font, fontSize=9, leading=12, textColor=HexColor("#6B7280"), spaceAfter=14)
    quote_style = ParagraphStyle(
        "quote", fontName=head_font, fontSize=16, leading=22, textColor=accent, leftIndent=8 * mm, rightIndent=8 * mm, spaceBefore=8, spaceAfter=12
    )
    body_style = ParagraphStyle(
        "body", fontName=body_font, fontSize=10, leading=15, alignment=TA_JUSTIFY, textColor=HexColor("#1F2430"), spaceAfter=8
    )
    caption_style = ParagraphStyle("caption", fontName=body_font, fontSize=8, leading=11, textColor=HexColor("#6B7280"), spaceBefore=3, spaceAfter=12)

    log: list[str] = [
        "[preflight] Profile: PDF/X-4:2010 (simulated - no ICC output intent embedded)",
        "[preflight] Trim 210 x 297 mm, bleed 3 mm, trim and bleed boxes set",
    ]
    if head_embedded and body_embedded:
        log.append("[fonts] Proof fonts embedded as TrueType subsets")
    else:
        log.append("[fonts] Base-14 fallback in use (not embedded). Install Georgia, Arial, Liberation, or DejaVu to embed.")
    log.append(f"[fonts] Brand fonts '{ctx.heading_font}' / '{ctx.body_font}' are not embedded in proofs")

    warnings = 0
    cmyk = 0

    def image_flow(index: int) -> list:
        nonlocal warnings, cmyk
        ref = ctx.images[index]
        scale = min(text_w / ref.width, MAX_IMAGE_H / ref.height)
        placed_w, placed_h = ref.width * scale, ref.height * scale
        ppi = ref.width / (placed_w / 72)
        note = f"[image] {ref.filename}: {ref.color_space}, {ref.width}x{ref.height}px, {ppi:.0f} ppi placed"
        if ref.color_space == "CMYK":
            cmyk += 1
            warnings += 1
            note += " | CMYK source flagged; sRGB derivative placed in this proof"
        if ppi < 150:
            warnings += 1
            note += " | below 150 ppi, may print soft"
        log.append(note)
        items: list = [Image(str(ref.path), width=placed_w, height=placed_h)]
        if index < len(story.captions):
            items.append(Paragraph(escape(story.captions[index]), caption_style))
        else:
            items.append(Spacer(1, 10))
        return [KeepTogether(items)]

    flow: list = []
    if story.section:
        flow.append(Paragraph(escape(story.section.upper()), section_style))
    flow.append(Paragraph(escape(story.headline), headline_style))
    if story.deck:
        flow.append(Paragraph(escape(story.deck), deck_style))
    if story.byline:
        flow.append(Paragraph(escape(story.byline), byline_style))
    if ctx.images:
        flow.extend(image_flow(0))
    if story.pullquote:
        flow.append(Paragraph("\u201c" + escape(story.pullquote) + "\u201d", quote_style))
    for paragraph in story.paragraphs:
        flow.append(Paragraph(escape(paragraph), body_style))
    for index in range(1, len(ctx.images)):
        flow.extend(image_flow(index))

    def decorate(canvas, doc) -> None:
        canvas.saveState()
        canvas.setTrimBox((BLEED, BLEED, page_w - BLEED, page_h - BLEED))
        canvas.setBleedBox((0, 0, page_w, page_h))
        band_y = page_h - BLEED - HEADER_H
        canvas.setFillColor(primary)
        canvas.rect(0, band_y, page_w, HEADER_H + BLEED, stroke=0, fill=1)
        canvas.setFillColor(accent)
        canvas.rect(0, band_y - 1.2 * mm, page_w, 1.2 * mm, stroke=0, fill=1)
        x = BLEED + MARGIN
        if ctx.logo_path and ctx.logo_path.exists():
            try:
                reader = ImageReader(str(ctx.logo_path))
                iw, ih = reader.getSize()
                logo_h = 10 * mm
                logo_w = logo_h * iw / ih
                canvas.drawImage(reader, x, band_y + 4 * mm, logo_w, logo_h, mask="auto")
                x += logo_w + 4 * mm
            except Exception:
                pass
        canvas.setFillColor(on_primary)
        canvas.setFont(head_font, 13)
        canvas.drawString(x, band_y + 6.5 * mm, story.brand_name)
        canvas.setFont(body_font, 9)
        canvas.drawRightString(page_w - BLEED - MARGIN, band_y + 6.5 * mm, story.issue_label)
        canvas.setFillColor(HexColor("#6B7280"))
        canvas.setFont(body_font, 8)
        canvas.drawString(BLEED + MARGIN, BLEED + 9 * mm, story.section or story.brand_name)
        canvas.drawRightString(page_w - BLEED - MARGIN, BLEED + 9 * mm, f"{doc.page}")
        canvas.restoreState()

    top = page_h - BLEED - HEADER_H - 10 * mm
    bottom = BLEED + 16 * mm
    frame = Frame(BLEED + MARGIN, bottom, text_w, top - bottom, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="main")
    doc = BaseDocTemplate(
        str(path),
        pagesize=(page_w, page_h),
        title=story.headline,
        author=story.brand_name,
        subject=story.issue_label,
        creator="Content Hub",
    )
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=decorate, pagesize=(page_w, page_h))])
    doc.build(flow)
    pages = doc.page
    log.append(f"[result] {pages} page(s) written, {warnings} warning(s)")
    return {
        "standard": "PDF/X-4:2010 (simulated)",
        "trim_mm": "210x297",
        "bleed_mm": 3,
        "pages": pages,
        "images": len(ctx.images),
        "cmyk_images": cmyk,
        "warnings": warnings,
        "log": log,
    }
