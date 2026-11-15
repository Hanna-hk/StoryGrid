import re
import shutil
from datetime import date
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.color_space import ColorError, inspect_and_derivative
from app.database import STORAGE_DIR, relative_storage
from app.models import Asset, ContentBlock, Edition, utcnow
from app.parser import ParserError, parse_layout
from app.idml import INDD_MESSAGE, idml_to_drafts
from app.pdf_reader import read_pdf
from app.templates_catalog import TEMPLATE_IDS

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".gif"}
TEXT_EXT = {".txt", ".md", ".json"}
PDF_EXT = {".pdf"}
IDML_EXT = {".idml"}
ALLOWED_EXT = IMAGE_EXT | TEXT_EXT | PDF_EXT | IDML_EXT
MIME = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".json": "application/json",
    ".pdf": "application/pdf",
    ".idml": "application/vnd.adobe.indesign-idml-package",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def sanitize_filename(filename: str) -> str:
    name = Path(filename or "file").name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return name or "file"


def _allocate(folder: Path, filename: str) -> Path:
    safe = sanitize_filename(filename)
    candidate = folder / safe
    stem, suffix = candidate.stem, candidate.suffix
    number = 2
    while candidate.exists():
        candidate = folder / f"{stem}-{number}{suffix}"
        number += 1
    return candidate


def _store_image(db: Session, edition: Edition, folder: Path, path: Path) -> None:
    """Record an image and write its sRGB web derivative under a name that cannot collide."""
    web_path = _allocate(folder, f"{path.stem}-srgb.jpg")
    try:
        inspected = inspect_and_derivative(path, web_path)
    except ColorError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    db.add(
        Asset(
            edition_id=edition.id,
            kind="image",
            filename=path.name,
            stored_path=relative_storage(path),
            web_path=relative_storage(web_path),
            color_space=str(inspected["color_space"]),
            width=int(inspected["width"]),
            height=int(inspected["height"]),
            mime=MIME.get(path.suffix.lower(), "image/jpeg"),
        )
    )


def create_edition_from_uploads(
    db: Session,
    *,
    project_id: int,
    title: str,
    issue_label: str,
    publish_date: date,
    template_id: str,
    uploads: list[tuple[str, bytes]],
) -> Edition:
    if template_id not in TEMPLATE_IDS:
        raise HTTPException(status_code=400, detail="Unknown template.")
    title = title.strip()
    issue_label = issue_label.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Issue title is required.")
    if not issue_label:
        raise HTTPException(status_code=400, detail="Issue label is required.")
    if len(title) > 200 or len(issue_label) > 80:
        raise HTTPException(status_code=400, detail="Title or issue label is too long.")
    if not uploads:
        raise HTTPException(status_code=400, detail="Add a layout file or an image.")
    if len(uploads) > 40:
        raise HTTPException(status_code=400, detail="Upload up to 40 files at a time.")
    for filename, data in uploads:
        suffix = Path(filename).suffix.lower()
        if suffix == ".indd":
            raise HTTPException(status_code=400, detail=INDD_MESSAGE.format(name=sanitize_filename(filename)))
        if suffix not in ALLOWED_EXT:
            raise HTTPException(
                status_code=400,
                detail=f"{sanitize_filename(filename)} is not a layout or image type this desk can store.",
            )
        if not data:
            raise HTTPException(status_code=400, detail=f"{sanitize_filename(filename)} is empty.")

    edition = Edition(
        project_id=project_id,
        title=title,
        issue_label=issue_label,
        publish_date=publish_date,
        status="draft",
        template_id=template_id,
        content_updated_at=utcnow(),
    )
    db.add(edition)
    db.flush()
    folder = STORAGE_DIR / "uploads" / str(edition.id)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        next_position = 0
        saw_content = False

        def add_blocks(drafts) -> None:
            nonlocal next_position, saw_content
            for draft in drafts:
                db.add(
                    ContentBlock(
                        edition_id=edition.id,
                        block_type=draft.block_type,
                        content=draft.content,
                        position=next_position,
                        updated_at=utcnow(),
                    )
                )
                next_position += 1
                saw_content = True

        for filename, data in uploads:
            path = _allocate(folder, filename)
            path.write_bytes(data)
            suffix = path.suffix.lower()
            if suffix in TEXT_EXT:
                drafts = parse_layout(path.name, data)
                db.add(
                    Asset(
                        edition_id=edition.id,
                        kind="metadata" if suffix == ".json" else "text",
                        filename=path.name,
                        stored_path=relative_storage(path),
                        web_path=None,
                        color_space="n/a",
                        mime=MIME.get(suffix, "text/plain"),
                    )
                )
                add_blocks(drafts)
            elif suffix in IDML_EXT:
                drafts = idml_to_drafts(path.name, data)
                db.add(
                    Asset(
                        edition_id=edition.id,
                        kind="idml",
                        filename=path.name,
                        stored_path=relative_storage(path),
                        web_path=None,
                        color_space="n/a",
                        mime=MIME[".idml"],
                    )
                )
                add_blocks(drafts)
            elif suffix in PDF_EXT:
                extracted = read_pdf(path.name, data)
                if not extracted.drafts and not extracted.images:
                    raise HTTPException(
                        status_code=400,
                        detail=f"{path.name} has no readable text or images. Scanned PDFs need OCR first.",
                    )
                db.add(
                    Asset(
                        edition_id=edition.id,
                        kind="pdf",
                        filename=path.name,
                        stored_path=relative_storage(path),
                        web_path=None,
                        color_space="n/a",
                        mime=MIME[".pdf"],
                    )
                )
                add_blocks(extracted.drafts)
                for image_name, blob in extracted.images:
                    image_path = _allocate(folder, image_name)
                    image_path.write_bytes(blob)
                    try:
                        _store_image(db, edition, folder, image_path)
                        saw_content = True
                    except HTTPException:
                        image_path.unlink(missing_ok=True)  # skip an unreadable embedded image
            else:
                _store_image(db, edition, folder, path)
                saw_content = True
        if not saw_content:
            raise HTTPException(status_code=400, detail="Add a layout file or an image.")
        db.flush()
        existing = list(
            db.scalars(select(ContentBlock).where(ContentBlock.edition_id == edition.id).order_by(ContentBlock.position))
        )
        if not any(block.block_type == "headline" for block in existing):
            for block in existing:
                block.position += 1
            db.add(
                ContentBlock(
                    edition_id=edition.id,
                    block_type="headline",
                    content=title,
                    position=0,
                    updated_at=utcnow(),
                )
            )
        db.flush()
        return edition
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
