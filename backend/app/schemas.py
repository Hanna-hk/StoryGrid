from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class BrandIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    primary_color: str
    secondary_color: str
    accent_color: str
    heading_font: str = Field(min_length=1, max_length=80)
    body_font: str = Field(min_length=1, max_length=80)
    voice_notes: str = Field(default="", max_length=500)
    trademark: str = Field(default="", max_length=160)


class BrandOut(BaseModel):
    id: int
    name: str
    primary_color: str
    secondary_color: str
    accent_color: str
    heading_font: str
    body_font: str
    voice_notes: str
    trademark: str
    logo_url: str | None


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    brand_id: int
    brand_name: str


class TemplateOut(BaseModel):
    id: str
    name: str
    description: str


class BlockOut(BaseModel):
    id: int
    block_type: str
    content: str
    position: int
    updated_at: datetime


class AssetOut(BaseModel):
    id: int
    kind: str
    filename: str
    url: str
    web_url: str | None
    color_space: str
    width: int | None
    height: int | None


class OutputOut(BaseModel):
    id: int
    channel: str
    template_id: str
    file_url: str | None
    copy_text: str
    html: str | None
    meta: dict[str, Any]
    created_at: datetime


class ApprovalOut(BaseModel):
    id: int
    reviewer: str
    role: str
    decision: str
    comment: str
    created_at: datetime


class EditionSummary(BaseModel):
    id: int
    project_id: int
    project_name: str
    brand_name: str
    title: str
    issue_label: str
    publish_date: date
    status: str
    template_id: str
    has_outputs: bool


class EditionDetail(EditionSummary):
    content_updated_at: datetime
    stale: bool
    brand: BrandOut
    blocks: list[BlockOut]
    assets: list[AssetOut]
    outputs: list[OutputOut]
    approvals: list[ApprovalOut]


class BlockIn(BaseModel):
    content: str


class EditionPatch(BaseModel):
    template_id: str


class GenerateIn(BaseModel):
    channels: list[str] = Field(min_length=1)


class WorkflowIn(BaseModel):
    action: str
    reviewer: str
    comment: str = ""
