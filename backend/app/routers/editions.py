import re
import shutil
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import MAX_UPLOAD_BYTES, STORAGE_DIR, get_db
from app.edition_view import _outputs_are_stale, to_detail, to_summary
from app.ingest import create_edition_from_uploads, sanitize_filename
from app.models import Approval, Asset, ChannelOutput, ContentBlock, Edition, Project, utcnow
from app.parser import ParserError
from app.schemas import AssetOut, BlockIn, EditionDetail, EditionPatch, EditionSummary, GenerateIn, WorkflowIn
from app.templates_catalog import TEMPLATE_IDS
from app.transformer import generate_outputs
from app.workflow import WorkflowError, apply_workflow
from app.database import public_url

router = APIRouter(prefix="/api", tags=["editions"])

ROLES = {"editor", "art_director", "publisher"}


def current_role(x_role: Annotated[str, Header()] = "editor") -> str:
    """Demo identity. The frontend sends the acting role in `X-Role`; swap for real auth in production."""
    role = x_role.strip().lower()
    if role not in ROLES:
        raise HTTPException(status_code=400, detail="Unknown role. Use editor, art_director, or publisher.")
    return role


def _edition(db: Session, edition_id: int) -> Edition:
    edition = db.get(Edition, edition_id)
    if edition is None:
        raise HTTPException(status_code=404, detail="Issue not found.")
    return edition


def _prepare_for_change(db: Session, edition: Edition) -> None:
    """Content edits are blocked once distributed; earlier sign-offs are withdrawn."""
    if edition.status == "distributed":
        raise HTTPException(status_code=409, detail="This issue is distributed and locked.")
    if edition.status in {"in_review", "approved"}:
        edition.status = "draft"
        db.add(
            Approval(
                edition_id=edition.id,
                reviewer="System",
                role="system",
                decision="reopened",
                comment="Content changed after submission. The issue returned to draft.",
            )
        )


@router.get("/editions", response_model=list[EditionSummary])
def list_editions(
    project_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[EditionSummary]:
    stmt = select(Edition).order_by(Edition.publish_date.desc(), Edition.id.desc())
    if project_id is not None:
        stmt = stmt.where(Edition.project_id == project_id)
    if status_filter:
        stmt = stmt.where(Edition.status == status_filter)
    return [to_summary(db, edition) for edition in db.scalars(stmt)]


@router.post("/upload", response_model=EditionDetail, status_code=201)
def upload_edition(
    project_id: int = Form(...),
    title: str = Form(...),
    issue_label: str = Form(...),
    publish_date: date = Form(...),
    template_id: str = Form("cover-story"),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> EditionDetail:
    if db.get(Project, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    uploads: list[tuple[str, bytes]] = []
    for item in files:
        name = item.filename or "file"
        data = item.file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail=f"{sanitize_filename(name)} is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        uploads.append((name, data))
    try:
        edition = create_edition_from_uploads(
            db,
            project_id=project_id,
            title=title,
            issue_label=issue_label,
            publish_date=publish_date,
            template_id=template_id,
            uploads=uploads,
        )
        db.commit()
    except ParserError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=exc.message) from exc
    except Exception:
        db.rollback()
        raise
    return to_detail(db, edition)


@router.get("/editions/{edition_id}", response_model=EditionDetail)
def get_edition(edition_id: int, db: Session = Depends(get_db)) -> EditionDetail:
    return to_detail(db, _edition(db, edition_id))


@router.patch("/editions/{edition_id}", response_model=EditionDetail)
def patch_edition(edition_id: int, payload: EditionPatch, db: Session = Depends(get_db)) -> EditionDetail:
    edition = _edition(db, edition_id)
    if payload.template_id not in TEMPLATE_IDS:
        raise HTTPException(status_code=400, detail="Unknown template.")
    if payload.template_id != edition.template_id:
        _prepare_for_change(db, edition)
        edition.template_id = payload.template_id
        edition.content_updated_at = utcnow()
        db.commit()
    return to_detail(db, edition)


@router.put("/editions/{edition_id}/blocks/{block_id}", response_model=EditionDetail)
def update_block(edition_id: int, block_id: int, payload: BlockIn, db: Session = Depends(get_db)) -> EditionDetail:
    edition = _edition(db, edition_id)
    block = db.get(ContentBlock, block_id)
    if block is None or block.edition_id != edition.id:
        raise HTTPException(status_code=404, detail="Block not found on this issue.")
    content = re.sub(r"\s+", " ", payload.content).strip()
    if not content:
        raise HTTPException(status_code=400, detail="A block cannot be empty.")
    if len(content) > 5000:
        raise HTTPException(status_code=400, detail="A block can hold up to 5,000 characters.")
    if content != block.content:
        _prepare_for_change(db, edition)
        now = utcnow()
        block.content = content
        block.updated_at = now
        edition.content_updated_at = now
        db.commit()
    return to_detail(db, edition)


@router.post("/editions/{edition_id}/generate", response_model=EditionDetail)
def generate(edition_id: int, payload: GenerateIn, db: Session = Depends(get_db)) -> EditionDetail:
    edition = _edition(db, edition_id)
    if edition.status == "distributed":
        raise HTTPException(status_code=409, detail="This issue is distributed and locked.")
    generate_outputs(db, edition, payload.channels)
    db.commit()
    return to_detail(db, edition)


@router.post("/editions/{edition_id}/workflow", response_model=EditionDetail)
def run_workflow(
    edition_id: int,
    payload: WorkflowIn,
    role: str = Depends(current_role),
    db: Session = Depends(get_db),
) -> EditionDetail:
    edition = _edition(db, edition_id)
    channels = set(db.scalars(select(ChannelOutput.channel).where(ChannelOutput.edition_id == edition.id)))
    try:
        apply_workflow(db, edition, channels, payload.action, role, payload.reviewer, payload.comment)
    except WorkflowError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    if payload.action in {"approve", "distribute"}:
        blocks = list(db.scalars(select(ContentBlock).where(ContentBlock.edition_id == edition.id)))
        outputs = list(db.scalars(select(ChannelOutput).where(ChannelOutput.edition_id == edition.id)))
        if _outputs_are_stale(edition, blocks, outputs):
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Outputs are out of date with the latest content. Regenerate them first.",
            )
    db.commit()
    return to_detail(db, edition)


@router.delete("/editions/{edition_id}", status_code=204)
def delete_edition(edition_id: int, db: Session = Depends(get_db)) -> None:
    edition = _edition(db, edition_id)
    if edition.status == "distributed":
        raise HTTPException(status_code=409, detail="Distributed issues cannot be deleted.")
    from app.routers.campaign import delete_campaign_for_edition

    delete_campaign_for_edition(db, edition.id)
    for model in (Approval, ChannelOutput, ContentBlock, Asset):
        db.execute(delete(model).where(model.edition_id == edition.id))
    db.delete(edition)
    db.commit()
    for folder in (STORAGE_DIR / "uploads" / str(edition_id), STORAGE_DIR / "exports" / str(edition_id)):
        shutil.rmtree(folder, ignore_errors=True)


class MediaAssetOut(AssetOut):
    edition_id: int
    edition_title: str
    issue_label: str
    project_name: str


@router.get("/assets", response_model=list[MediaAssetOut])
def list_assets(kind: str | None = None, db: Session = Depends(get_db)) -> list[MediaAssetOut]:
    stmt = (
        select(Asset, Edition, Project)
        .join(Edition, Edition.id == Asset.edition_id)
        .join(Project, Project.id == Edition.project_id)
        .order_by(Asset.created_at.desc(), Asset.id.desc())
    )
    if kind:
        stmt = stmt.where(Asset.kind == kind)
    return [
        MediaAssetOut(
            id=asset.id,
            kind=asset.kind,
            filename=asset.filename,
            url=public_url(asset.stored_path) or "",
            web_url=public_url(asset.web_path),
            color_space=asset.color_space,
            width=asset.width,
            height=asset.height,
            edition_id=edition.id,
            edition_title=edition.title,
            issue_label=edition.issue_label,
            project_name=project.name,
        )
        for asset, edition, project in db.execute(stmt)
    ]
