"""Reads an existing PDF layout into content blocks and images.

Structure is inferred from typography: the largest type is the headline, larger-than-body
type after it is the deck, "By ..." lines are the byline, quoted large type is the pull quote,
smaller type is captions, and everything at body size is body text. Running headers and
footers (top and bottom 8% of a page) are ignored.
"""
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

try:
    import pymupdf
except ImportError:  # older PyMuPDF releases expose the module as `fitz`
    import fitz as pymupdf  # type: ignore[no-redef]

from app.parser import BlockDraft, ParserError

PDF_MAX_PAGES = 100
PDF_MAX_IMAGES = 12
MIN_IMAGE_SIDE = 200  # px; skips icons, rules, and small logos
BAND = 0.08
BYLINE_RE = re.compile(r"^(by|interview by|words by|text by|story by|photos? by|photography by|reported by)\b", re.I)
QUOTE_CHARS = "\"'\u201c\u201d\u2018\u2019\u00ab\u00bb\u201e"
TERMINAL = (".", "!", "?", ":", "\"", "\u201d", "\u2019", "\u00bb")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".gif"}


@dataclass
class ExtractedPdf:
    drafts: list[BlockDraft]
    images: list[tuple[str, bytes]]


@dataclass
class _Unit:
    text: str
    size: float
    bold: bool
    page: int
    y0: float
    y1: float
    band: bool


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _join(first: str, second: str) -> str:
    if first.endswith("-") and second[:1].islower():
        return first[:-1] + second
    return f"{first} {second}"


def _units(doc) -> list[_Unit]:
    units: list[_Unit] = []
    for page_no, page in enumerate(doc):
        height = page.rect.height or 1
        for block in page.get_text("dict").get("blocks", []):
            if block.get("type") != 0:
                continue
            current: _Unit | None = None
            for line in block.get("lines", []):
                spans = [s for s in line.get("spans", []) if s["text"].strip()]
                if not spans:
                    continue
                text = "".join(s["text"] for s in line["spans"]).strip()
                chars = sum(len(s["text"].strip()) for s in spans)
                size = round(sum(s["size"] * len(s["text"].strip()) for s in spans) / chars * 2) / 2
                bold_chars = sum(len(s["text"].strip()) for s in spans if (s["flags"] & 16) or "bold" in s["font"].lower())
                bold = bold_chars > chars / 2
                y0, y1 = line["bbox"][1], line["bbox"][3]
                if current is not None and abs(current.size - size) <= 0.5:
                    current.text = _join(current.text, text)
                    current.y1 = y1
                else:
                    middle = (y0 + y1) / 2 / height
                    current = _Unit(text, size, bold, page_no, y0, y1, middle < BAND or middle > 1 - BAND)
                    units.append(current)
    return units


def _classify(units: list[_Unit]) -> list[BlockDraft]:
    content = [u for u in units if not u.band]
    if not content and not units:
        return []
    weights: Counter[float] = Counter()
    for unit in content or units:
        weights[unit.size] += len(unit.text)
    body_size = weights.most_common(1)[0][0]
    top = max(unit.size for unit in units)
    headline_size = top if top >= body_size * 1.35 else None

    section = deck = byline = pullquote = ""
    headline_parts: list[str] = []
    headline_closed = False
    bodies: list[tuple[str, int]] = []
    captions: list[str] = []

    def is_headline(unit: _Unit) -> bool:
        return headline_size is not None and abs(unit.size - headline_size) <= 0.5

    for unit in units:
        if unit.band and not is_headline(unit):
            continue
        text = _clean(unit.text)
        if not text:
            continue
        if is_headline(unit) and not headline_closed:
            headline_parts.append(text)
            continue
        if headline_parts:
            headline_closed = True
        before_headline = headline_size is not None and not headline_parts
        body_started = bool(bodies)
        if before_headline and not section and len(text) <= 40 and unit.size <= body_size * 1.25:
            section = text.title() if text.isupper() else text
            continue
        if not body_started and not byline and BYLINE_RE.match(text) and len(text) <= 120:
            byline = text
            continue
        if unit.size > body_size * 1.1:
            if text[0] in QUOTE_CHARS and not pullquote:
                pullquote = text.strip(QUOTE_CHARS + " ")
                continue
            if not deck and not body_started and headline_parts:
                deck = text
                continue
            subhead = unit.bold and len(text) < 80 and not text.endswith(TERMINAL)
            if not pullquote and not subhead and len(text) <= 300 and (deck or body_started):
                pullquote = text.strip(QUOTE_CHARS + " ")
                continue
        elif unit.size < body_size * 0.92:
            captions.append(text)
            continue
        if bodies and bodies[-1][1] == unit.page - 1 and not bodies[-1][0].endswith(TERMINAL) and text[:1].islower():
            bodies[-1] = (_join(bodies[-1][0], text), unit.page)
        else:
            bodies.append((text, unit.page))

    drafts: list[BlockDraft] = []

    def add(block_type: str, content_text: str) -> None:
        if content_text:
            drafts.append(BlockDraft(block_type, content_text, len(drafts)))

    add("section", section)
    add("headline", " ".join(headline_parts))
    add("deck", deck)
    add("byline", byline)
    add("pullquote", pullquote)
    for text, _ in bodies:
        add("body", text)
    for caption in captions:
        add("caption", caption)
    return drafts


def _images(doc, stem: str) -> list[tuple[str, bytes]]:
    seen: set[int] = set()
    found: list[tuple[str, bytes]] = []
    for page_no, page in enumerate(doc):
        for image in page.get_images(full=True):
            xref = image[0]
            if xref in seen:
                continue
            seen.add(xref)
            if len(found) >= PDF_MAX_IMAGES:
                return found
            try:
                info = doc.extract_image(xref)
            except Exception:
                continue
            if not info or min(info["width"], info["height"]) < MIN_IMAGE_SIDE:
                continue
            ext = "." + info["ext"].lower()
            blob = info["image"]
            if ext not in IMAGE_EXT:
                try:
                    pix = pymupdf.Pixmap(doc, xref)
                    if pix.n - pix.alpha >= 4:
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    blob, ext = pix.tobytes("png"), ".png"
                except Exception:
                    continue
            found.append((f"{stem}-p{page_no + 1}-{len(found) + 1}{ext}", blob))
    return found


def read_pdf(filename: str, data: bytes) -> ExtractedPdf:
    name = Path(filename).name
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ParserError(f"Could not read {name} as a PDF.") from exc
    try:
        if doc.needs_pass:
            raise ParserError(f"{name} is password protected. Remove the password and upload it again.")
        if doc.page_count > PDF_MAX_PAGES:
            raise ParserError(f"{name} has {doc.page_count} pages. The limit is {PDF_MAX_PAGES}.")
        try:
            drafts = _classify(_units(doc))
            images = _images(doc, Path(filename).stem)
        except ParserError:
            raise
        except Exception as exc:
            raise ParserError(f"Could not extract content from {name}.") from exc
        return ExtractedPdf(drafts, images)
    finally:
        doc.close()
