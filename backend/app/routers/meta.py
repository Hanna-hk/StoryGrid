from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.edition_view import _outputs_are_stale, to_summary
from app.models import ChannelOutput, ContentBlock, Edition
from app.schemas import EditionSummary, TemplateOut
from app.templates_catalog import CHANNEL_IDS, TEMPLATES

router = APIRouter(prefix="/api", tags=["meta"])


class DashboardOut(BaseModel):
    total: int
    counts: dict[str, int]
    stale: int
    recent: list[EditionSummary]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/templates", response_model=list[TemplateOut])
def list_templates() -> list[dict[str, str]]:
    return TEMPLATES


@router.get("/channels")
def list_channels() -> list[str]:
    return CHANNEL_IDS


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    editions = list(db.scalars(select(Edition).order_by(Edition.created_at.desc(), Edition.id.desc())))
    counts = {"draft": 0, "in_review": 0, "changes_requested": 0, "approved": 0, "distributed": 0}
    stale = 0
    for edition in editions:
        counts[edition.status] = counts.get(edition.status, 0) + 1
        blocks = list(db.scalars(select(ContentBlock).where(ContentBlock.edition_id == edition.id)))
        outputs = list(db.scalars(select(ChannelOutput).where(ChannelOutput.edition_id == edition.id)))
        if _outputs_are_stale(edition, blocks, outputs):
            stale += 1
    return DashboardOut(
        total=len(editions),
        counts=counts,
        stale=stale,
        recent=[to_summary(db, edition) for edition in editions[:6]],
    )
