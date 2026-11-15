from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    primary_color: Mapped[str] = mapped_column(String(7))
    secondary_color: Mapped[str] = mapped_column(String(7))
    accent_color: Mapped[str] = mapped_column(String(7))
    heading_font: Mapped[str] = mapped_column(String(80))
    body_font: Mapped[str] = mapped_column(String(80))
    voice_notes: Mapped[str] = mapped_column(Text, default="")
    logo_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Trademark line stamped on every social post, e.g. "kleiner & bold™". Empty = brand name + ™.
    trademark: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id"))
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Edition(Base):
    __tablename__ = "editions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(200))
    issue_label: Mapped[str] = mapped_column(String(80))
    publish_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    template_id: Mapped[str] = mapped_column(String(64), default="cover-story")
    content_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id"))
    kind: Mapped[str] = mapped_column(String(32))
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(Text)
    web_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    color_space: Mapped[str] = mapped_column(String(32), default="n/a")
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mime: Mapped[str] = mapped_column(String(80), default="application/octet-stream")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ContentBlock(Base):
    __tablename__ = "content_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id"))
    block_type: Mapped[str] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChannelOutput(Base):
    __tablename__ = "channel_outputs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id"))
    channel: Mapped[str] = mapped_column(String(32))
    template_id: Mapped[str] = mapped_column(String(64))
    file_path: Mapped[str] = mapped_column(Text)
    copy_text: Mapped[str] = mapped_column(Text, default="")
    meta_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id"))
    reviewer: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(32))
    decision: Mapped[str] = mapped_column(String(32))
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------
# Social campaign: magazine -> post ideas -> platform posts -> schedule
# ---------------------------------------------------------------------------


class Campaign(Base):
    """One social campaign per edition. `stage` drives the 7-step flow in the UI."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id"), unique=True)
    # new -> ideas -> posts -> schedule -> scheduled
    stage: Mapped[str] = mapped_column(String(32), default="new")
    busy: Mapped[bool] = mapped_column(Boolean, default=False)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    progress_note: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    notice: Mapped[str] = mapped_column(Text, default="")  # non-blocking warnings, e.g. image service unreachable
    channels_json: Mapped[str] = mapped_column(Text, default='["instagram","linkedin","x","tiktok"]')
    requested_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_language: Mapped[str] = mapped_column(String(16), default="")
    translated: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_used: Mapped[str] = mapped_column(String(80), default="")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    posts_per_week: Mapped[int] = mapped_column(Integer, default=3)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Berlin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SourcePage(Base):
    """A readable unit of the uploaded media: a PDF page, a photo, or a text/IDML story."""

    __tablename__ = "source_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id"))
    page_no: Mapped[int] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(String(16))  # pdf | image | text | idml
    label: Mapped[str] = mapped_column(String(200), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    text_source: Mapped[str] = mapped_column(String(16), default="none")  # embedded | ocr | none
    heading: Mapped[str] = mapped_column(Text, default="")
    heading_score: Mapped[float] = mapped_column(Float, default=0.0)
    image_path: Mapped[str | None] = mapped_column(Text, nullable=True)  # render of the page / the photo
    photo_path: Mapped[str | None] = mapped_column(Text, nullable=True)  # best photo on the page, if any
    photos_json: Mapped[str] = mapped_column(Text, default="[]")  # every photo found on the page (relative paths)


class PostIdea(Base):
    __tablename__ = "post_ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(Text)
    angle: Mapped[str] = mapped_column(Text, default="")
    why: Mapped[str] = mapped_column(Text, default="")
    facts_json: Mapped[str] = mapped_column(Text, default="[]")
    pages_json: Mapped[str] = mapped_column(Text, default="[]")
    image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_mode: Mapped[str] = mapped_column(String(16), default="page")  # photo | page
    image_source: Mapped[str] = mapped_column(String(16), default="article")  # article | generated | page
    image_prompt: Mapped[str] = mapped_column(Text, default="")  # English prompt for generated pictures
    generated_json: Mapped[str] = mapped_column(Text, default="[]")  # generated pictures for this idea
    status: Mapped[str] = mapped_column(String(16), default="proposed")  # proposed | approved | rejected
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SocialPost(Base):
    __tablename__ = "social_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"))
    idea_id: Mapped[int] = mapped_column(ForeignKey("post_ideas.id"))
    channel: Mapped[str] = mapped_column(String(16))
    headline: Mapped[str] = mapped_column(Text, default="")
    subline: Mapped[str] = mapped_column(Text, default="")
    caption: Mapped[str] = mapped_column(Text, default="")
    hashtags_json: Mapped[str] = mapped_column(Text, default="[]")
    slides_json: Mapped[str] = mapped_column(Text, default="[]")
    image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_source: Mapped[str] = mapped_column(String(16), default="animated")  # animated | sora
    status: Mapped[str] = mapped_column(String(24), default="draft")  # draft | approved | changes_requested
    feedback: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(Integer, default=1)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # local wall time in campaign tz
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
