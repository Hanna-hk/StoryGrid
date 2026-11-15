"""Step 1 (input data): turn every uploaded file of an edition into readable "source pages".

A 30-page magazine PDF becomes 30 pages, each with a rendered picture (for the AI to look at
and for post backgrounds), its text (embedded, or OCR for scanned magazines), the biggest
heading on the page, and the biggest embedded photo if there is one.
"""
from __future__ import annotations

import io
import re
import statistics
from collections.abc import Callable
from pathlib import Path

from PIL import Image
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

import json

from app import ai, ocr
from app.photos import crop_photos
from app.translate import detect_language as _detect
from app.database import STORAGE_DIR, relative_storage
from app.idml import read_idml_stories
from app.models import Asset, ContentBlock, Edition, SourcePage

try:
    import pymupdf
except ImportError:  # pragma: no cover
    import fitz as pymupdf  # type: ignore[no-redef]

PAGE_LONG_SIDE = 1400  # px of rendered page images
MIN_TEXT_FOR_EMBEDDED = 80  # fewer embedded chars than this = treat page as scanned
Progress = Callable[[int, str], None]


def campaign_dir(edition_id: int) -> Path:
    folder = STORAGE_DIR / "campaign" / str(edition_id)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _clean(text: str) -> str:
    text = re.sub(r"-\n(?=[a-zäöüß])", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _save_jpeg(image: Image.Image, path: Path, long_side: int = PAGE_LONG_SIDE) -> None:
    image = image.convert("RGB")
    image.thumbnail((long_side, long_side), Image.Resampling.LANCZOS)
    image.save(path, "JPEG", quality=86)


def _heading_from_spans(page) -> tuple[str, float]:
    """Largest type on a digital PDF page and how much larger it is than body text."""
    sizes: list[tuple[float, str, int]] = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line.get("spans", [])).strip()
            if text and line.get("spans"):
                size = max(span["size"] for span in line["spans"])
                sizes.append((size, text, len(text)))
    if not sizes:
        return "", 0.0
    weights: dict[float, int] = {}
    for size, _, chars in sizes:
        weights[round(size)] = weights.get(round(size), 0) + chars
    body = max(weights, key=weights.get)
    top = max(size for size, _, _ in sizes)
    heading = " ".join(text for size, text, _ in sizes if size >= top - 0.5)
    return heading[:200], (top / body if body else 0.0)


def _heading_from_ocr(lines: list[ocr.OcrLine]) -> tuple[str, float]:
    if not lines:
        return "", 0.0
    heights = [line.height for line in lines if len(line.text) > 3]
    if not heights:
        return "", 0.0
    median = statistics.median(heights)
    top = max(heights)
    heading = " ".join(line.text for line in sorted(lines, key=lambda l: l.y) if line.height >= top * 0.8 and len(line.text) > 2)
    return heading[:200], (top / median if median else 0.0)


def _best_photo(doc, page, page_area: float) -> Image.Image | None:
    """Largest embedded image that is a real photo, not the whole-page scan."""
    best = None
    best_area = 0.0
    for info in page.get_images(full=True):
        xref = info[0]
        try:
            rects = page.get_image_rects(xref)
        except Exception:
            rects = []
        shown = max((r.width * r.height for r in rects), default=0.0)
        if shown <= 0 or shown > page_area * 0.85 or shown < page_area * 0.06:
            continue
        if shown > best_area:
            try:
                pix = pymupdf.Pixmap(doc, xref)
                if pix.n - pix.alpha >= 4:
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                if min(pix.width, pix.height) < 300:
                    continue
                best = Image.open(io.BytesIO(pix.tobytes("png")))
                best_area = shown
            except Exception:
                continue
    return best


def build_source_pages(db: Session, edition: Edition, progress: Progress) -> list[SourcePage]:
    existing = list(db.scalars(select(SourcePage).where(SourcePage.edition_id == edition.id).order_by(SourcePage.page_no)))
    if existing:
        return existing
    folder = campaign_dir(edition.id)
    assets = list(db.scalars(select(Asset).where(Asset.edition_id == edition.id).order_by(Asset.id)))
    use_ocr = ai.provider() is None and ocr.engine() is not None
    pages: list[SourcePage] = []
    pdf_image_names: set[str] = set()

    pdf_assets = [a for a in assets if a.kind == "pdf"]
    total_pdf_pages = 0
    for asset in pdf_assets:
        with pymupdf.open(STORAGE_DIR / asset.stored_path) as doc:
            total_pdf_pages += doc.page_count
    done = 0

    for asset in pdf_assets:
        stem = Path(asset.filename).stem
        pdf_image_names.add(stem)
        with pymupdf.open(STORAGE_DIR / asset.stored_path) as doc:
            for index, page in enumerate(doc):
                done += 1
                progress(5 + int(60 * done / max(total_pdf_pages, 1)), f"Reading page {done} of {total_pdf_pages}")
                number = len(pages) + 1
                zoom = PAGE_LONG_SIDE / max(page.rect.width, page.rect.height)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                render = folder / f"page-{number:03d}.jpg"
                _save_jpeg(Image.open(io.BytesIO(pix.tobytes("png"))), render)

                text = _clean(page.get_text())
                text_source = "embedded" if len(text) >= MIN_TEXT_FOR_EMBEDDED else "none"
                heading, score = _heading_from_spans(page) if text_source == "embedded" else ("", 0.0)
                if text_source == "none" and use_ocr:
                    progress(5 + int(60 * done / max(total_pdf_pages, 1)), f"OCR page {done} of {total_pdf_pages}")
                    lines = ocr.read_lines(render)
                    ocr_text = _clean(" ".join(line.text for line in lines))  # already in reading order
                    if ocr_text:
                        text, text_source = ocr_text, "ocr"
                        heading, score = _heading_from_ocr(lines)

                # The article's own photos: embedded photos (digital PDFs) or photos cut out of the scan.
                photos: list[str] = []
                photo = _best_photo(doc, page, page.rect.width * page.rect.height)
                if photo is not None:
                    target = folder / f"page-{number:03d}-photo.jpg"
                    _save_jpeg(photo, target, 1800)
                    photos.append(relative_storage(target))
                else:
                    try:
                        photos += [relative_storage(p) for p in crop_photos(render, folder, f"page-{number:03d}")]
                    except Exception:
                        pass  # detection is best effort
                photo_path = photos[0] if photos else None

                source = SourcePage(
                    edition_id=edition.id,
                    page_no=number,
                    origin="pdf",
                    label=f"{asset.filename} p.{index + 1}",
                    text=text[:12000],
                    text_source=text_source,
                    heading=heading,
                    heading_score=round(score, 2),
                    image_path=relative_storage(render),
                    photo_path=photo_path,
                    photos_json=json.dumps(photos),
                )
                db.add(source)
                pages.append(source)

    for asset in assets:
        if asset.kind == "image" and asset.web_path:
            # Images extracted from an uploaded PDF are already covered by its pages.
            if any(asset.filename.startswith(stem + "-p") for stem in pdf_image_names):
                continue
            number = len(pages) + 1
            source = SourcePage(
                edition_id=edition.id,
                page_no=number,
                origin="image",
                label=asset.filename,
                text="",
                image_path=asset.web_path,
                photo_path=asset.web_path,
                photos_json=json.dumps([asset.web_path]),
            )
            db.add(source)
            pages.append(source)
        elif asset.kind == "idml":
            data = (STORAGE_DIR / asset.stored_path).read_bytes()
            for story_no, story in enumerate(read_idml_stories(asset.filename, data), start=1):
                first = story.split("\n\n", 1)[0]
                source = SourcePage(
                    edition_id=edition.id,
                    page_no=len(pages) + 1,
                    origin="idml",
                    label=f"{asset.filename} story {story_no}",
                    text=_clean(story)[:12000],
                    text_source="embedded",
                    heading=first[:200] if len(first) <= 120 else "",
                    heading_score=2.0 if len(first) <= 120 else 0.0,
                )
                db.add(source)
                pages.append(source)

    if any(a.kind in {"text", "metadata"} for a in assets):
        blocks = list(db.scalars(select(ContentBlock).where(ContentBlock.edition_id == edition.id).order_by(ContentBlock.position)))
        text = " ".join(b.content for b in blocks if b.block_type in {"headline", "deck", "body", "pullquote"})
        headline = next((b.content for b in blocks if b.block_type == "headline"), edition.title)
        if text:
            source = SourcePage(
                edition_id=edition.id,
                page_no=len(pages) + 1,
                origin="text",
                label="Text layout",
                text=text[:12000],
                text_source="embedded",
                heading=headline,
                heading_score=2.0,
            )
            db.add(source)
            pages.append(source)

    db.flush()
    return pages


def reset_source_pages(db: Session, edition_id: int) -> None:
    db.execute(delete(SourcePage).where(SourcePage.edition_id == edition_id))


def page_image_bytes(page: SourcePage, long_side: int = 1100) -> bytes | None:
    if not page.image_path:
        return None
    path = STORAGE_DIR / page.image_path
    if not path.exists():
        return None
    with Image.open(path) as image:
        image = image.convert("RGB")
        image.thumbnail((long_side, long_side))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=72)
        return buffer.getvalue()


def detect_language(text: str) -> str:
    return _detect(text, minimum_words=20)
