import json
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import STORAGE_DIR, public_url
from app.models import Approval, Asset, Brand, ChannelOutput, ContentBlock, Edition, Project
from app.schemas import (
    ApprovalOut,
    AssetOut,
    BlockOut,
    BrandOut,
    EditionDetail,
    EditionSummary,
    OutputOut,
    ProjectOut,
)
from app.templates_catalog import CHANNEL_IDS


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def brand_out(brand: Brand) -> BrandOut:
    return BrandOut(
        id=brand.id,
        name=brand.name,
        primary_color=brand.primary_color,
        secondary_color=brand.secondary_color,
        accent_color=brand.accent_color,
        heading_font=brand.heading_font,
        body_font=brand.body_font,
        voice_notes=brand.voice_notes,
        trademark=brand.trademark or "",
        logo_url=public_url(brand.logo_path),
    )


def project_out(project: Project, brand: Brand) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        brand_id=brand.id,
        brand_name=brand.name,
    )


def _load_project(db: Session, edition: Edition) -> tuple[Project, Brand]:
    project = db.get(Project, edition.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project missing for this issue.")
    brand = db.get(Brand, project.brand_id)
    if brand is None:
        raise HTTPException(status_code=404, detail="Brand missing for this issue.")
    return project, brand


def to_summary(db: Session, edition: Edition) -> EditionSummary:
    project, brand = _load_project(db, edition)
    count = db.scalar(
        select(func.count()).select_from(ChannelOutput).where(ChannelOutput.edition_id == edition.id)
    )
    return EditionSummary(
        id=edition.id,
        project_id=project.id,
        project_name=project.name,
        brand_name=brand.name,
        title=edition.title,
        issue_label=edition.issue_label,
        publish_date=edition.publish_date,
        status=edition.status,
        template_id=edition.template_id,
        has_outputs=bool(count),
    )


def _outputs_are_stale(edition: Edition, blocks: list[ContentBlock], outputs: list[ChannelOutput]) -> bool:
    if not outputs:
        return False
    latest = _aware(edition.content_updated_at)
    for block in blocks:
        latest = max(latest, _aware(block.updated_at))
    return any(_aware(output.created_at) < latest for output in outputs)


def to_detail(db: Session, edition: Edition) -> EditionDetail:
    project, brand = _load_project(db, edition)
    blocks = list(
        db.scalars(
            select(ContentBlock)
            .where(ContentBlock.edition_id == edition.id)
            .order_by(ContentBlock.position, ContentBlock.id)
        )
    )
    assets = list(db.scalars(select(Asset).where(Asset.edition_id == edition.id).order_by(Asset.id)))
    outputs = list(db.scalars(select(ChannelOutput).where(ChannelOutput.edition_id == edition.id)))
    order = {channel: index for index, channel in enumerate(CHANNEL_IDS)}
    outputs.sort(key=lambda item: order.get(item.channel, 99))
    approvals = list(
        db.scalars(
            select(Approval)
            .where(Approval.edition_id == edition.id)
            .order_by(Approval.created_at.desc(), Approval.id.desc())
        )
    )
    output_models: list[OutputOut] = []
    for output in outputs:
        html = None
        if output.channel == "newsletter" and output.file_path:
            file_path = STORAGE_DIR / output.file_path
            if file_path.exists():
                html = file_path.read_text(encoding="utf-8")
        try:
            meta = json.loads(output.meta_json or "{}")
            if not isinstance(meta, dict):
                meta = {}
        except json.JSONDecodeError:
            meta = {}
        output_models.append(
            OutputOut(
                id=output.id,
                channel=output.channel,
                template_id=output.template_id,
                file_url=public_url(output.file_path),
                copy_text=output.copy_text,
                html=html,
                meta=meta,
                created_at=output.created_at,
            )
        )
    summary = to_summary(db, edition)
    return EditionDetail(
        **summary.model_dump(),
        content_updated_at=edition.content_updated_at,
        stale=_outputs_are_stale(edition, blocks, outputs),
        brand=brand_out(brand),
        blocks=[
            BlockOut(
                id=block.id,
                block_type=block.block_type,
                content=block.content,
                position=block.position,
                updated_at=block.updated_at,
            )
            for block in blocks
        ],
        assets=[
            AssetOut(
                id=asset.id,
                kind=asset.kind,
                filename=asset.filename,
                url=public_url(asset.stored_path) or "",
                web_url=public_url(asset.web_path),
                color_space=asset.color_space,
                width=asset.width,
                height=asset.height,
            )
            for asset in assets
        ],
        outputs=output_models,
        approvals=[
            ApprovalOut(
                id=item.id,
                reviewer=item.reviewer,
                role=item.role,
                decision=item.decision,
                comment=item.comment,
                created_at=item.created_at,
            )
            for item in approvals
        ],
    )
