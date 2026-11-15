import io
import re
import time

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import MAX_LOGO_BYTES, STORAGE_DIR, get_db, relative_storage
from app.edition_view import brand_out
from app.models import Brand, Edition, Project, utcnow
from app.schemas import BrandIn, BrandOut

router = APIRouter(prefix="/api", tags=["brands"])
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _validate(payload: BrandIn) -> None:
    for label, value in (
        ("Primary", payload.primary_color),
        ("Secondary", payload.secondary_color),
        ("Accent", payload.accent_color),
    ):
        if not HEX.match(value):
            raise HTTPException(status_code=400, detail=f"{label} color must look like #1B2230.")
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="Brand name is required.")


def _apply(brand: Brand, payload: BrandIn) -> None:
    brand.name = payload.name.strip()
    brand.primary_color = payload.primary_color.upper()
    brand.secondary_color = payload.secondary_color.upper()
    brand.accent_color = payload.accent_color.upper()
    brand.heading_font = payload.heading_font.strip()
    brand.body_font = payload.body_font.strip()
    brand.voice_notes = payload.voice_notes.strip()
    brand.trademark = payload.trademark.strip()


def _mark_outputs_stale(db: Session, brand_id: int) -> None:
    """Brand changes alter every output, so bump the edition timestamp to flag them stale."""
    project_ids = select(Project.id).where(Project.brand_id == brand_id)
    db.execute(update(Edition).where(Edition.project_id.in_(project_ids)).values(content_updated_at=utcnow()))


def _get(db: Session, brand_id: int) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(status_code=404, detail="Brand not found.")
    return brand


@router.get("/brands", response_model=list[BrandOut])
def list_brands(db: Session = Depends(get_db)) -> list[BrandOut]:
    return [brand_out(brand) for brand in db.scalars(select(Brand).order_by(Brand.name))]


@router.post("/brands", response_model=BrandOut, status_code=201)
def create_brand(payload: BrandIn, db: Session = Depends(get_db)) -> BrandOut:
    _validate(payload)
    brand = Brand()
    _apply(brand, payload)
    db.add(brand)
    db.commit()
    return brand_out(brand)


@router.put("/brands/{brand_id}", response_model=BrandOut)
def update_brand(brand_id: int, payload: BrandIn, db: Session = Depends(get_db)) -> BrandOut:
    _validate(payload)
    brand = _get(db, brand_id)
    _apply(brand, payload)
    _mark_outputs_stale(db, brand.id)
    db.commit()
    return brand_out(brand)


@router.post("/brands/{brand_id}/logo", response_model=BrandOut)
def upload_logo(brand_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)) -> BrandOut:
    brand = _get(db, brand_id)
    data = file.file.read(MAX_LOGO_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The logo file is empty.")
    if len(data) > MAX_LOGO_BYTES:
        raise HTTPException(status_code=413, detail="Logo files can be up to 5 MB.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.load()
            logo = image.convert("RGBA")
    except Exception as exc:
        raise HTTPException(status_code=400, detail="That file is not a readable image.") from exc
    logo.thumbnail((800, 800))
    target = STORAGE_DIR / "brands" / f"brand-{brand.id}-{int(time.time())}.png"
    logo.save(target, "PNG")
    previous = brand.logo_path
    brand.logo_path = relative_storage(target)
    _mark_outputs_stale(db, brand.id)
    db.commit()
    if previous:
        (STORAGE_DIR / previous).unlink(missing_ok=True)
    return brand_out(brand)
