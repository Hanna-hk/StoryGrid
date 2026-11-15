"""Social campaign API: the 7-step flow.

1 input data (existing /api/upload)      -> POST /editions/{id}/campaign/analyze
2 AI proposes number + topics of posts    -> ideas: approve / reject / edit / regenerate with feedback
3 AI generates posts per platform         -> POST /campaigns/{id}/ideas/approve
4 accept or give feedback per post        -> PATCH /posts/{id}, POST /posts/{id}/regenerate
5 posting schedule                        -> POST /campaigns/{id}/posts/approve (builds schedule)
6 accept or move dates                    -> PATCH /posts/{id} {scheduled_at}, POST /campaigns/{id}/schedule/approve
7 save + remind                           -> GET /reminders, calendar.ics, export.zip, POST /posts/{id}/posted
"""
from __future__ import annotations

import json
import os
import shutil
import threading
import uuid
import zipfile
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import ai, imagegen, scheduler, translate
from app.campaign_ai import CHANNELS, CAPTION_LIMITS, IdeaDraft, PostDraft, propose_ideas, write_posts
from app.campaign_render import SPECS, Look, render_image, render_video
from app.imagegen import GenerationError
from app.campaign_source import build_source_pages, campaign_dir, reset_source_pages
from app.database import STORAGE_DIR, SessionLocal, get_db, public_url, relative_storage
from app.models import Brand, Campaign, Edition, PostIdea, Project, SocialPost, SourcePage, utcnow

router = APIRouter(prefix="/api", tags=["campaign"])

STAGES = ["new", "ideas", "posts", "schedule", "scheduled"]
JOBS: dict[int, dict[str, Any]] = {}  # campaign_id -> {"progress": int, "note": str}
SYNC_JOBS = os.environ.get("CONTENT_HUB_SYNC_JOBS") == "1"  # tests run jobs inline


# ----------------------------------------------------------------------------- schemas


class AnalyzeIn(BaseModel):
    count: int | None = Field(default=None, ge=1, le=12)
    channels: list[str] = Field(default_factory=lambda: list(CHANNELS), min_length=1)
    restart: bool = False


class FeedbackIn(BaseModel):
    feedback: str = Field(default="", max_length=2000)
    count: int | None = Field(default=None, ge=1, le=12)


class IdeaPatch(BaseModel):
    status: str | None = None
    title: str | None = Field(default=None, max_length=200)
    angle: str | None = Field(default=None, max_length=2000)
    image_path: str | None = None
    image_mode: str | None = None


class PostPatch(BaseModel):
    headline: str | None = Field(default=None, max_length=200)
    subline: str | None = Field(default=None, max_length=300)
    caption: str | None = Field(default=None, max_length=5000)
    hashtags: list[str] | None = None
    slides: list[str] | None = None
    status: str | None = None
    feedback: str | None = Field(default=None, max_length=2000)
    scheduled_at: datetime | None = None


class ScheduleIn(BaseModel):
    start_date: date | None = None
    posts_per_week: int = Field(default=3, ge=1, le=7)
    timezone: str = "Europe/Berlin"


class BackIn(BaseModel):
    stage: str


class PostedIn(BaseModel):
    posted: bool = True


class PromptIn(BaseModel):
    prompt: str = Field(default="", max_length=1000)


# ----------------------------------------------------------------------------- loading helpers


def _campaign(db: Session, campaign_id: int) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return campaign


def _edition_brand(db: Session, edition_id: int) -> tuple[Edition, Brand]:
    edition = db.get(Edition, edition_id)
    if edition is None:
        raise HTTPException(status_code=404, detail="Issue not found.")
    project = db.get(Project, edition.project_id)
    brand = db.get(Brand, project.brand_id) if project else None
    if brand is None:
        raise HTTPException(status_code=404, detail="Brand missing for this issue.")
    return edition, brand


def _look(brand: Brand) -> Look:
    logo = (STORAGE_DIR / brand.logo_path) if brand.logo_path else None
    return Look(brand.primary_color, brand.accent_color, brand.name, brand.trademark or "", logo)


def _channels(campaign: Campaign) -> list[str]:
    try:
        value = json.loads(campaign.channels_json)
        return [c for c in CHANNELS if c in value] or list(CHANNELS)
    except json.JSONDecodeError:
        return list(CHANNELS)


def _ideas(db: Session, campaign_id: int) -> list[PostIdea]:
    return list(db.scalars(select(PostIdea).where(PostIdea.campaign_id == campaign_id).order_by(PostIdea.position, PostIdea.id)))


def _posts(db: Session, campaign_id: int) -> list[SocialPost]:
    return list(db.scalars(select(SocialPost).where(SocialPost.campaign_id == campaign_id).order_by(SocialPost.id)))


def _pages(db: Session, edition_id: int) -> list[SourcePage]:
    return list(db.scalars(select(SourcePage).where(SourcePage.edition_id == edition_id).order_by(SourcePage.page_no)))


def _require_idle(campaign: Campaign) -> None:
    if campaign.busy:
        raise HTTPException(status_code=409, detail="The AI is still working on this campaign. Wait a moment.")


def _require_stage(campaign: Campaign, *stages: str) -> None:
    if campaign.stage not in stages:
        raise HTTPException(status_code=409, detail=f"This step is not available while the campaign is at '{campaign.stage}'.")


def _tz(name: str) -> str:
    try:
        ZoneInfo(name)
        return name
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Unknown time zone.") from exc


def _remove_file(relative: str | None) -> None:
    if relative and relative.startswith("campaign/"):
        (STORAGE_DIR / relative).unlink(missing_ok=True)


# ----------------------------------------------------------------------------- output


def _post_out(post: SocialPost) -> dict:
    hashtags = json.loads(post.hashtags_json or "[]")
    full = (post.caption + ("\n\n" + " ".join(hashtags) if hashtags else "")).strip()
    spec = SPECS[post.channel]
    return {
        "id": post.id,
        "idea_id": post.idea_id,
        "channel": post.channel,
        "headline": post.headline,
        "subline": post.subline,
        "caption": post.caption,
        "hashtags": hashtags,
        "slides": json.loads(post.slides_json or "[]"),
        "full_text": full,
        "characters": len(full),
        "limit": CAPTION_LIMITS[post.channel],
        "image_url": public_url(post.image_path),
        "video_url": public_url(post.video_path),
        "video_source": post.video_source,
        "width": spec["size"][0],
        "height": spec["size"][1],
        "format": spec["format"],
        "status": post.status,
        "feedback": post.feedback,
        "version": post.version,
        "scheduled_at": post.scheduled_at.isoformat(timespec="minutes") if post.scheduled_at else None,
        "posted_at": post.posted_at.isoformat() if post.posted_at else None,
        "updated_at": post.updated_at.isoformat() if post.updated_at else None,
    }


def campaign_out(db: Session, campaign: Campaign) -> dict:
    edition, brand = _edition_brand(db, campaign.edition_id)
    pages = _pages(db, edition.id)
    ideas = _ideas(db, campaign.id)
    posts = _posts(db, campaign.id)
    by_idea: dict[int, list[dict]] = {}
    order = {c: i for i, c in enumerate(CHANNELS)}
    for post in sorted(posts, key=lambda p: order.get(p.channel, 9)):
        by_idea.setdefault(post.idea_id, []).append(_post_out(post))
    job = JOBS.get(campaign.id, {})
    photos_by_page = {p.page_no: json.loads(p.photos_json or "[]") for p in pages}

    def article_photos(idea: PostIdea) -> list[dict]:
        out, seen = [], set()
        for page_no in json.loads(idea.pages_json or "[]"):
            for rel in photos_by_page.get(page_no, []):
                if rel not in seen:
                    seen.add(rel)
                    out.append({"path": rel, "url": public_url(rel), "page": page_no})
        return out

    return {
        "id": campaign.id,
        "edition_id": edition.id,
        "edition_title": edition.title,
        "issue_label": edition.issue_label,
        "brand_name": brand.name,
        "trademark": brand.trademark or f"{brand.name}™",
        "stage": campaign.stage,
        "busy": campaign.busy,
        "progress": job.get("progress", campaign.progress) if campaign.busy else 100,
        "progress_note": job.get("note", campaign.progress_note) if campaign.busy else "",
        "error": campaign.error,
        "channels": _channels(campaign),
        "requested_count": campaign.requested_count,
        "source_language": campaign.source_language,
        "translated": campaign.translated,
        "ai_used": campaign.ai_used,
        "start_date": campaign.start_date.isoformat() if campaign.start_date else None,
        "posts_per_week": campaign.posts_per_week,
        "timezone": campaign.timezone,
        "ai": ai.status(),
        "media": imagegen.status(),
        "translation": translate.status(),
        "notice": campaign.notice,
        "pages": [
            {
                "page_no": p.page_no,
                "label": p.label,
                "origin": p.origin,
                "image_url": public_url(p.image_path),
                "image_path": p.image_path,
                "photo_url": public_url(p.photo_path),
                "photo_path": p.photo_path,
                "photos": [{"path": rel, "url": public_url(rel)} for rel in photos_by_page.get(p.page_no, [])],
                "heading": p.heading,
                "text_source": p.text_source,
                "characters": len(p.text),
            }
            for p in pages
        ],
        "ideas": [
            {
                "id": idea.id,
                "position": idea.position,
                "title": idea.title,
                "angle": idea.angle,
                "why": idea.why,
                "facts": json.loads(idea.facts_json or "[]"),
                "pages": json.loads(idea.pages_json or "[]"),
                "image_url": public_url(idea.image_path),
                "image_path": idea.image_path,
                "image_mode": idea.image_mode,
                "image_source": idea.image_source,
                "image_prompt": idea.image_prompt,
                "article_photos": article_photos(idea),
                "generated": [{"path": rel, "url": public_url(rel)} for rel in json.loads(idea.generated_json or "[]")],
                "status": idea.status,
                "version": idea.version,
                "posts": by_idea.get(idea.id, []),
            }
            for idea in ideas
        ],
    }


# ----------------------------------------------------------------------------- background jobs


def _start_job(db: Session, campaign: Campaign, note: str, work: Callable[[Session, Campaign, Callable[[int, str], None]], None]) -> None:
    _require_idle(campaign)
    campaign.busy = True
    campaign.error = ""
    campaign.progress = 0
    campaign.progress_note = note
    db.commit()
    JOBS[campaign.id] = {"progress": 0, "note": note}
    campaign_id = campaign.id

    def runner() -> None:
        def progress(value: int, text: str) -> None:
            JOBS[campaign_id] = {"progress": max(0, min(99, value)), "note": text}

        with SessionLocal() as session:
            target = session.get(Campaign, campaign_id)
            try:
                work(session, target, progress)
                target.busy = False
                target.updated_at = utcnow()
                session.commit()
            except Exception as exc:  # report every failure to the UI instead of hanging
                session.rollback()
                target = session.get(Campaign, campaign_id)
                target.busy = False
                target.error = exc.detail if isinstance(exc, HTTPException) else str(exc) or exc.__class__.__name__
                session.commit()
            finally:
                JOBS.pop(campaign_id, None)

    if SYNC_JOBS:
        runner()
        db.expire_all()
    else:
        threading.Thread(target=runner, daemon=True).start()


def reset_stuck_jobs() -> None:
    """A restart kills running threads; don't leave campaigns marked busy forever."""
    with SessionLocal() as db:
        for campaign in db.scalars(select(Campaign).where(Campaign.busy.is_(True))):
            campaign.busy = False
            campaign.error = "The server restarted while this step was running. Please run it again."
        db.commit()


# ----------------------------------------------------------------------------- idea + post building


def _idea_image(edition_id: int, draft: IdeaDraft, pages: dict[int, SourcePage]) -> tuple[str | None, str, str]:
    """(path, mode, source). Preference: the article's own photo > (generated later) > whole page."""
    order = ([draft.image_page] if draft.image_page else []) + [p for p in draft.pages if p != draft.image_page]
    for page_no in order:
        page = pages.get(page_no)
        if page is None:
            continue
        photos = json.loads(page.photos_json or "[]")
        if photos:
            return photos[0], "photo", "article"
    page = pages.get(draft.image_page or 0) or next((pages[p] for p in order if p in pages), None) or next(iter(pages.values()), None)
    if page is None:
        return None, "page", "page"
    if draft.photo_box and page.image_path:
        # the AI pointed at a photo the detector missed: cut it out
        with Image.open(STORAGE_DIR / page.image_path) as raw:
            w, h = raw.size
            x0, y0, x1, y1 = draft.photo_box
            crop = raw.convert("RGB").crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
        if min(crop.size) >= 300:
            target = campaign_dir(edition_id) / f"crop-{uuid.uuid4().hex[:10]}.jpg"
            crop.save(target, "JPEG", quality=90)
            rel = relative_storage(target)
            page.photos_json = json.dumps(json.loads(page.photos_json or "[]") + [rel])
            return rel, "photo", "article"
    return page.image_path, "page", "page"


def _generate_picture(edition_id: int, idea: PostIdea, prompt: str = "", portrait: bool = True) -> str:
    """Create a new picture for the idea, remember it, return its storage path. Raises GenerationError."""
    prompt = (prompt or idea.image_prompt or f"{idea.title}. {idea.angle}").strip()
    prompt = translate.to_english(prompt)
    image = imagegen.generate_image(prompt, portrait=portrait)
    target = campaign_dir(edition_id) / f"gen-{idea.id:04d}-{uuid.uuid4().hex[:8]}.jpg"
    image.save(target, "JPEG", quality=90)
    rel = relative_storage(target)
    idea.image_prompt = prompt
    idea.generated_json = json.dumps(json.loads(idea.generated_json or "[]") + [rel])
    return rel


def _note(campaign: Campaign, text: str) -> None:
    if text not in (campaign.notice or ""):
        campaign.notice = (campaign.notice + "\n" if campaign.notice else "") + text


AUTO_GENERATE = os.environ.get("CONTENT_HUB_AUTO_GENERATE", "1") != "0"


def _store_ideas(db: Session, campaign: Campaign, edition: Edition, drafts: list[IdeaDraft], start_position: int) -> None:
    pages = {p.page_no: p for p in _pages(db, edition.id)}
    created = []
    for offset, draft in enumerate(drafts):
        image_path, mode, source = _idea_image(edition.id, draft, pages)
        idea = PostIdea(
            campaign_id=campaign.id,
            position=start_position + offset,
            title=draft.title,
            angle=draft.angle,
            why=draft.why,
            facts_json=json.dumps(draft.facts),
            pages_json=json.dumps(draft.pages),
            image_path=image_path,
            image_mode=mode,
            image_source=source,
            image_prompt=draft.image_prompt,
            status="proposed",
        )
        db.add(idea)
        created.append(idea)
    db.flush()
    # No photo in the article for this story: generate one instead of showing the whole page.
    if AUTO_GENERATE and imagegen.image_provider():
        for idea in created:
            if idea.image_source != "page":
                continue
            try:
                idea.image_path, idea.image_mode, idea.image_source = _generate_picture(edition.id, idea), "photo", "generated"
            except GenerationError as exc:
                _note(campaign, f"Could not generate pictures ({exc}). Showing the magazine page instead; try 'Change picture' later.")
                break


def _draft(idea: PostIdea) -> IdeaDraft:
    pages = json.loads(idea.pages_json or "[]")
    return IdeaDraft(idea.title, idea.angle, idea.why, pages, pages[0] if pages else None, None, json.loads(idea.facts_json or "[]"), idea.image_prompt)


def _delete_posts(db: Session, posts: list[SocialPost]) -> None:
    for post in posts:
        _remove_file(post.image_path)
        _remove_file(post.video_path)
        db.delete(post)


def _clip_path(edition_id: int, post: SocialPost) -> Path:
    folder = campaign_dir(edition_id) / "clips"
    folder.mkdir(exist_ok=True)
    return folder / f"post-{post.id}.mp4"


def _scenes(db: Session, idea: PostIdea) -> list[tuple[Path, str]]:
    """Video scenes: the idea's picture, the article's other photos, then generated pictures."""
    paths: list[tuple[str, str]] = []
    if idea.image_path:
        paths.append((idea.image_path, idea.image_mode))
    page_nos = json.loads(idea.pages_json or "[]")
    for page in db.scalars(select(SourcePage).where(SourcePage.edition_id == _campaign(db, idea.campaign_id).edition_id)):
        if page.page_no in page_nos:
            paths += [(rel, "photo") for rel in json.loads(page.photos_json or "[]")]
    paths += [(rel, "photo") for rel in json.loads(idea.generated_json or "[]")]
    seen, out = set(), []
    for rel, mode in paths:
        if rel not in seen and (STORAGE_DIR / rel).exists():
            seen.add(rel)
            out.append((STORAGE_DIR / rel, mode))
    return out[:5]


def _render(post: SocialPost, idea: PostIdea, look: Look, edition_id: int, db: Session | None = None) -> None:
    folder = campaign_dir(edition_id) / "posts"
    folder.mkdir(exist_ok=True)
    source = (STORAGE_DIR / idea.image_path) if idea.image_path else None
    base = f"{idea.id:04d}-{post.channel}-v{post.version}-{uuid.uuid4().hex[:6]}"
    old_image, old_video = post.image_path, post.video_path
    image = folder / f"{base}.jpg"
    render_image(post.channel, image, source, idea.image_mode, None, look, post.headline, post.subline)
    post.image_path = relative_storage(image)
    post.video_path = None
    if post.channel == "tiktok":
        video = folder / f"{base}.mp4"
        clip = _clip_path(edition_id, post) if post.id and post.video_source == "sora" else None
        scenes = _scenes(db, idea) if db is not None else ([(source, idea.image_mode)] if source else [])
        try:
            render_video(video, scenes, look, json.loads(post.slides_json or "[]"), clip if clip and clip.exists() else None)
            post.video_path = relative_storage(video)
        except Exception:
            video.unlink(missing_ok=True)  # video is a bonus; the 9:16 cover image is always there
    for old in (old_image, old_video):
        if old and old not in {post.image_path, post.video_path}:
            _remove_file(old)


def _apply_draft(post: SocialPost, draft: PostDraft) -> None:
    post.headline = draft.headline
    post.subline = draft.subline
    post.caption = draft.caption
    post.hashtags_json = json.dumps(draft.hashtags)
    post.slides_json = json.dumps(draft.slides)


def _build_posts(
    db: Session,
    campaign: Campaign,
    ideas: list[PostIdea],
    channels: list[str],
    progress: Callable[[int, str], None],
    feedback: str = "",
) -> None:
    edition, brand = _edition_brand(db, campaign.edition_id)
    look = _look(brand)
    pages = _pages(db, edition.id)
    total = max(1, len(ideas))
    for index, idea in enumerate(ideas):
        progress(int(100 * index / total), f"Writing posts for idea {index + 1} of {total}: {idea.title[:60]}")
        existing = {
            p.channel: p
            for p in db.scalars(select(SocialPost).where(SocialPost.idea_id == idea.id, SocialPost.channel.in_(channels)))
        }
        previous = {
            c: PostDraft(p.headline, p.subline, p.caption, json.loads(p.hashtags_json), json.loads(p.slides_json))
            for c, p in existing.items()
        }
        notes = feedback or "; ".join(p.feedback for p in existing.values() if p.feedback)
        drafts = write_posts(
            _draft(idea), pages, channels, brand.name, brand.voice_notes, edition.issue_label, notes, previous if notes else None,
            campaign.source_language,
        )
        if "tiktok" in channels and AUTO_GENERATE and imagegen.image_provider() and not json.loads(idea.generated_json or "[]"):
            progress(int(100 * (index + 0.4) / total), f"Generating a picture for the video of idea {index + 1}")
            try:
                _generate_picture(edition.id, idea)
            except GenerationError as exc:
                _note(campaign, f"Could not generate pictures ({exc}). Videos use the article's photos only.")
        progress(int(100 * (index + 0.6) / total), f"Rendering images{' and video' if 'tiktok' in channels else ''} for idea {index + 1}")
        for channel in channels:
            post = existing.get(channel)
            if post is None:
                post = SocialPost(campaign_id=campaign.id, idea_id=idea.id, channel=channel, version=1)
                db.add(post)
            else:
                post.version += 1
            _apply_draft(post, drafts[channel])
            post.status = "draft"
            post.feedback = ""
            post.updated_at = utcnow()
            _render(post, idea, look, edition.id, db)
        db.commit()


def _replan(db: Session, campaign: Campaign) -> None:
    ideas = [i for i in _ideas(db, campaign.id) if i.status == "approved"]
    posts = _posts(db, campaign.id)
    by_idea: dict[int, list[str]] = {}
    for post in posts:
        by_idea.setdefault(post.idea_id, []).append(post.channel)
    start = campaign.start_date or scheduler.default_start(campaign.timezone)
    campaign.start_date = start
    slots = scheduler.plan([i.id for i in ideas], by_idea, start, campaign.posts_per_week)
    for post in posts:
        post.scheduled_at = slots.get((post.idea_id, post.channel))


# ----------------------------------------------------------------------------- routes: campaign


@router.get("/ai/status")
def ai_status() -> dict:
    return {**ai.status(), "media": imagegen.status(), "translation": translate.status()}


@router.get("/editions/{edition_id}/campaign")
def get_campaign(edition_id: int, db: Session = Depends(get_db)) -> dict:
    _edition_brand(db, edition_id)
    campaign = db.scalar(select(Campaign).where(Campaign.edition_id == edition_id))
    if campaign is None:
        campaign = Campaign(edition_id=edition_id, stage="new")
        db.add(campaign)
        db.commit()
    return campaign_out(db, campaign)


@router.get("/campaigns/{campaign_id}")
def read_campaign(campaign_id: int, db: Session = Depends(get_db)) -> dict:
    return campaign_out(db, _campaign(db, campaign_id))


@router.post("/editions/{edition_id}/campaign/analyze")
def analyze(edition_id: int, payload: AnalyzeIn, db: Session = Depends(get_db)) -> dict:
    """Step 1 -> 2: read all media of the edition and propose post ideas."""
    get_campaign(edition_id, db)
    campaign = db.scalar(select(Campaign).where(Campaign.edition_id == edition_id))
    _require_idle(campaign)
    if campaign.stage not in {"new", "ideas"} and not payload.restart:
        raise HTTPException(status_code=409, detail="Posts already exist. Start over to propose new ideas.")
    channels = [c for c in CHANNELS if c in payload.channels]
    if not channels:
        raise HTTPException(status_code=400, detail="Pick at least one platform.")
    campaign.channels_json = json.dumps(channels)
    campaign.requested_count = payload.count
    restart = payload.restart

    def work(session: Session, target: Campaign, progress) -> None:
        edition, brand = _edition_brand(session, target.edition_id)
        if restart:
            reset_source_pages(session, edition.id)
        target.notice = ""
        progress(2, "Reading the uploaded media")
        pages = build_source_pages(session, edition, progress)
        session.commit()
        if not pages:
            raise HTTPException(status_code=400, detail="Nothing readable was uploaded for this edition.")
        progress(70, "AI is choosing the stories worth posting" if ai.provider() else "Finding stories in the text")
        result = propose_ideas(pages, target.requested_count, brand.name, brand.voice_notes, edition.issue_label)
        _delete_posts(session, _posts(session, target.id))
        session.execute(delete(PostIdea).where(PostIdea.campaign_id == target.id))
        _store_ideas(session, target, edition, result.ideas, 0)
        target.source_language = result.language
        target.translated = result.translated
        target.ai_used = result.engine
        target.stage = "ideas"
        target.start_date = None

    _start_job(db, campaign, "Starting", work)
    return campaign_out(db, campaign)


@router.post("/campaigns/{campaign_id}/ideas/regenerate")
def regenerate_ideas(campaign_id: int, payload: FeedbackIn, db: Session = Depends(get_db)) -> dict:
    """Keep approved ideas, replace the others using the client's feedback."""
    campaign = _campaign(db, campaign_id)
    _require_stage(campaign, "ideas")
    count = payload.count
    feedback = payload.feedback.strip()

    def work(session: Session, target: Campaign, progress) -> None:
        edition, brand = _edition_brand(session, target.edition_id)
        ideas = _ideas(session, target.id)
        keep = [i for i in ideas if i.status == "approved"]
        wanted = (count or target.requested_count or max(len(ideas), 1)) - len(keep)
        if count:
            target.requested_count = count
        progress(30, "Proposing new ideas")
        if wanted <= 0:
            return
        result = propose_ideas(
            _pages(session, edition.id), wanted, brand.name, brand.voice_notes, edition.issue_label, feedback, [i.title for i in keep]
        )
        for idea in ideas:
            if idea.status != "approved":
                _remove_file(idea.image_path if idea.image_path and "/crop-" in idea.image_path else None)
                session.delete(idea)
        _store_ideas(session, target, edition, result.ideas, max((i.position for i in keep), default=-1) + 1)

    _start_job(db, campaign, "Rethinking the ideas", work)
    return campaign_out(db, campaign)


@router.post("/ideas/{idea_id}/regenerate")
def regenerate_idea(idea_id: int, payload: FeedbackIn, db: Session = Depends(get_db)) -> dict:
    idea = db.get(PostIdea, idea_id)
    if idea is None:
        raise HTTPException(status_code=404, detail="Idea not found.")
    campaign = _campaign(db, idea.campaign_id)
    _require_stage(campaign, "ideas")
    feedback = payload.feedback.strip()

    def work(session: Session, target: Campaign, progress) -> None:
        edition, brand = _edition_brand(session, target.edition_id)
        current = session.get(PostIdea, idea_id)
        others = [i.title for i in _ideas(session, target.id) if i.id != idea_id]
        note = f"Replace the idea '{current.title}'. " + (feedback or "Suggest a different story.")
        progress(30, "Finding a better idea")
        result = propose_ideas(_pages(session, edition.id), 1, brand.name, brand.voice_notes, edition.issue_label, note, others + [current.title])
        new = result.ideas[0]
        pages = {p.page_no: p for p in _pages(session, edition.id)}
        current.title, current.angle, current.why = new.title, new.angle, new.why
        current.facts_json, current.pages_json = json.dumps(new.facts), json.dumps(new.pages)
        current.image_path, current.image_mode, current.image_source = _idea_image(edition.id, new, pages)
        current.image_prompt = new.image_prompt
        if current.image_source == "page" and AUTO_GENERATE and imagegen.image_provider():
            try:
                current.image_path, current.image_mode, current.image_source = _generate_picture(edition.id, current), "photo", "generated"
            except GenerationError as exc:
                _note(target, f"Could not generate a picture ({exc}).")
        current.status = "proposed"
        current.version += 1

    _start_job(db, campaign, "Finding a better idea", work)
    return campaign_out(db, campaign)


@router.patch("/ideas/{idea_id}")
def patch_idea(idea_id: int, payload: IdeaPatch, db: Session = Depends(get_db)) -> dict:
    idea = db.get(PostIdea, idea_id)
    if idea is None:
        raise HTTPException(status_code=404, detail="Idea not found.")
    campaign = _campaign(db, idea.campaign_id)
    _require_idle(campaign)
    if payload.status is not None:
        if payload.status not in {"proposed", "approved", "rejected"}:
            raise HTTPException(status_code=400, detail="Unknown idea status.")
        _require_stage(campaign, "ideas")
        idea.status = payload.status
    if payload.title is not None and payload.title.strip():
        idea.title = payload.title.strip()
    if payload.angle is not None:
        idea.angle = payload.angle.strip()
    if payload.image_path is not None:
        sources: dict[str, str] = {}
        for page in _pages(db, campaign.edition_id):
            if page.image_path:
                sources[page.image_path] = "article" if page.origin == "image" else "page"
            for rel in json.loads(page.photos_json or "[]"):
                sources[rel] = "article"
        for rel in json.loads(idea.generated_json or "[]"):
            sources[rel] = "generated"
        if payload.image_path not in sources and payload.image_path != idea.image_path:
            raise HTTPException(status_code=400, detail="Pick one of this edition's images.")
        idea.image_path = payload.image_path
        idea.image_source = sources.get(payload.image_path, idea.image_source)
        if payload.image_mode is None:
            idea.image_mode = "page" if idea.image_source == "page" else "photo"
    if payload.image_mode is not None:
        if payload.image_mode not in {"photo", "page"}:
            raise HTTPException(status_code=400, detail="Image style must be photo or page.")
        idea.image_mode = payload.image_mode
    if (payload.image_path is not None or payload.image_mode is not None) and campaign.stage != "ideas":
        _, brand = _edition_brand(db, campaign.edition_id)
        for post in db.scalars(select(SocialPost).where(SocialPost.idea_id == idea.id)):
            post.version += 1
            post.status = "draft"
            _render(post, idea, _look(brand), campaign.edition_id, db)
    db.commit()
    return campaign_out(db, campaign)


@router.post("/campaigns/{campaign_id}/ideas/approve")
def approve_ideas(campaign_id: int, db: Session = Depends(get_db)) -> dict:
    """Step 2 -> 3. Ideas still 'proposed' count as approved; rejected ones are dropped."""
    campaign = _campaign(db, campaign_id)
    _require_stage(campaign, "ideas")
    ideas = _ideas(db, campaign.id)
    if not any(i.status != "rejected" for i in ideas):
        raise HTTPException(status_code=400, detail="Approve at least one idea.")
    for idea in ideas:
        if idea.status == "proposed":
            idea.status = "approved"
    channels = _channels(campaign)

    def work(session: Session, target: Campaign, progress) -> None:
        approved = [i for i in _ideas(session, target.id) if i.status == "approved"]
        stale = [p for p in _posts(session, target.id) if p.idea_id not in {i.id for i in approved} or p.channel not in channels]
        _delete_posts(session, stale)
        session.flush()
        todo = [i for i in approved if {p.channel for p in _posts(session, target.id) if p.idea_id == i.id} != set(channels)]
        _build_posts(session, target, todo, channels, progress)
        target.stage = "posts"

    _start_job(db, campaign, "Writing the posts", work)
    return campaign_out(db, campaign)


@router.post("/ideas/{idea_id}/generate-image")
def generate_idea_image(idea_id: int, payload: PromptIn, db: Session = Depends(get_db)) -> dict:
    """Create a NEW picture for this idea (AI image generation) and use it for all its posts."""
    idea = db.get(PostIdea, idea_id)
    if idea is None:
        raise HTTPException(status_code=404, detail="Idea not found.")
    campaign = _campaign(db, idea.campaign_id)
    if imagegen.image_provider() is None:
        raise HTTPException(status_code=400, detail="Image generation is switched off (CONTENT_HUB_IMAGE_PROVIDER=off).")
    prompt = payload.prompt.strip()

    def work(session: Session, target: Campaign, progress) -> None:
        current = session.get(PostIdea, idea_id)
        edition, brand = _edition_brand(session, target.edition_id)
        progress(20, "Generating a new picture (this can take up to a minute)")
        current.image_path = _generate_picture(edition.id, current, prompt)
        current.image_mode, current.image_source = "photo", "generated"
        posts = list(session.scalars(select(SocialPost).where(SocialPost.idea_id == current.id)))
        for number, post in enumerate(posts):
            progress(60 + int(35 * number / max(len(posts), 1)), f"Redrawing the {post.channel} post")
            post.version += 1
            post.status = "draft"
            _render(post, current, _look(brand), edition.id, session)

    _start_job(db, campaign, "Generating a picture", work)
    return campaign_out(db, campaign)


@router.post("/posts/{post_id}/ai-video")
def generate_ai_video(post_id: int, payload: PromptIn, db: Session = Depends(get_db)) -> dict:
    """TikTok only: generate a real AI video clip (OpenAI Sora) and lay the text scenes and trademark over it."""
    post = db.get(SocialPost, post_id)
    if post is None or post.channel != "tiktok":
        raise HTTPException(status_code=404, detail="TikTok post not found.")
    campaign = _campaign(db, post.campaign_id)
    if imagegen.video_provider() is None:
        raise HTTPException(status_code=400, detail="AI video clips need OPENAI_API_KEY and CONTENT_HUB_VIDEO_PROVIDER=sora on the server.")
    prompt = payload.prompt.strip()

    def work(session: Session, target: Campaign, progress) -> None:
        current = session.get(SocialPost, post_id)
        idea = session.get(PostIdea, current.idea_id)
        edition, brand = _edition_brand(session, target.edition_id)
        progress(10, "Sora is generating the video clip (usually 1-5 minutes)")
        text = translate.to_english(prompt or idea.image_prompt or f"{idea.title}. {idea.angle}")
        imagegen.generate_video_clip(text, _clip_path(edition.id, current))
        progress(85, "Adding text scenes and trademark")
        current.video_source = "sora"
        current.version += 1
        current.status = "draft"
        _render(current, idea, _look(brand), edition.id, session)

    _start_job(db, campaign, "Generating an AI video clip", work)
    return campaign_out(db, campaign)


@router.post("/posts/{post_id}/animated-video")
def use_animated_video(post_id: int, db: Session = Depends(get_db)) -> dict:
    """Switch a TikTok post back from the AI clip to the animated photo video."""
    post = db.get(SocialPost, post_id)
    if post is None or post.channel != "tiktok":
        raise HTTPException(status_code=404, detail="TikTok post not found.")
    campaign = _campaign(db, post.campaign_id)
    _require_idle(campaign)
    _, brand = _edition_brand(db, campaign.edition_id)
    post.video_source = "animated"
    post.version += 1
    _render(post, db.get(PostIdea, post.idea_id), _look(brand), campaign.edition_id, db)
    db.commit()
    return campaign_out(db, campaign)


# ----------------------------------------------------------------------------- routes: posts


@router.post("/posts/{post_id}/regenerate")
def regenerate_post(post_id: int, payload: FeedbackIn, db: Session = Depends(get_db)) -> dict:
    post = db.get(SocialPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    campaign = _campaign(db, post.campaign_id)
    _require_stage(campaign, "posts", "schedule", "scheduled")
    idea_id, channel, feedback = post.idea_id, post.channel, payload.feedback.strip()
    post.feedback = feedback
    db.commit()

    def work(session: Session, target: Campaign, progress) -> None:
        idea = session.get(PostIdea, idea_id)
        keep = session.get(SocialPost, post_id).scheduled_at
        _build_posts(session, target, [idea], [channel], progress, feedback)
        session.get(SocialPost, post_id).scheduled_at = keep

    _start_job(db, campaign, f"Rewriting the {channel} post", work)
    return campaign_out(db, campaign)


@router.post("/ideas/{idea_id}/posts/regenerate")
def regenerate_idea_posts(idea_id: int, payload: FeedbackIn, db: Session = Depends(get_db)) -> dict:
    idea = db.get(PostIdea, idea_id)
    if idea is None:
        raise HTTPException(status_code=404, detail="Idea not found.")
    campaign = _campaign(db, idea.campaign_id)
    _require_stage(campaign, "posts")
    channels, feedback = _channels(campaign), payload.feedback.strip()

    def work(session: Session, target: Campaign, progress) -> None:
        _build_posts(session, target, [session.get(PostIdea, idea_id)], channels, progress, feedback)

    _start_job(db, campaign, "Rewriting all posts for this idea", work)
    return campaign_out(db, campaign)


@router.patch("/posts/{post_id}")
def patch_post(post_id: int, payload: PostPatch, db: Session = Depends(get_db)) -> dict:
    post = db.get(SocialPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    campaign = _campaign(db, post.campaign_id)
    _require_idle(campaign)
    visual = False
    if payload.headline is not None and payload.headline.strip() != post.headline:
        post.headline, visual = payload.headline.strip(), True
    if payload.subline is not None and payload.subline.strip() != post.subline:
        post.subline, visual = payload.subline.strip(), True
    if payload.slides is not None:
        slides = [s.strip() for s in payload.slides if s.strip()][:5]
        if slides != json.loads(post.slides_json or "[]"):
            post.slides_json, visual = json.dumps(slides), True
    if payload.caption is not None:
        post.caption = payload.caption.strip()
    if payload.hashtags is not None:
        tags = ["#" + t.strip().lstrip("#").replace(" ", "") for t in payload.hashtags if t.strip().lstrip("#")]
        post.hashtags_json = json.dumps(tags[:15])
    if payload.feedback is not None:
        post.feedback = payload.feedback.strip()
    if payload.status is not None:
        if payload.status not in {"draft", "approved", "changes_requested"}:
            raise HTTPException(status_code=400, detail="Unknown post status.")
        post.status = payload.status
    elif payload.headline is not None or payload.caption is not None or payload.subline is not None:
        post.status = "draft"
    if payload.scheduled_at is not None:
        _require_stage(campaign, "schedule", "scheduled")
        post.scheduled_at = payload.scheduled_at.replace(tzinfo=None, second=0, microsecond=0)
    if post.channel == "x":
        hashtags = json.loads(post.hashtags_json)
        if len(post.caption) + (len(" ".join(hashtags)) + 2 if hashtags else 0) > 280:
            raise HTTPException(status_code=400, detail="X posts can be at most 280 characters including hashtags.")
    if visual:
        _, brand = _edition_brand(db, campaign.edition_id)
        post.version += 1
        _render(post, db.get(PostIdea, post.idea_id), _look(brand), campaign.edition_id, db)
    post.updated_at = utcnow()
    db.commit()
    return campaign_out(db, campaign)


@router.post("/campaigns/{campaign_id}/posts/approve")
def approve_posts(campaign_id: int, db: Session = Depends(get_db)) -> dict:
    """Step 4 -> 5: approve every post that is not flagged, then propose a schedule."""
    campaign = _campaign(db, campaign_id)
    _require_idle(campaign)
    _require_stage(campaign, "posts")
    posts = _posts(db, campaign.id)
    if not posts:
        raise HTTPException(status_code=400, detail="There are no posts to approve.")
    flagged = [p for p in posts if p.status == "changes_requested"]
    if flagged:
        raise HTTPException(
            status_code=400,
            detail=f"{len(flagged)} post(s) are marked 'needs changes'. Regenerate or edit them first.",
        )
    for post in posts:
        post.status = "approved"
    _replan(db, campaign)
    campaign.stage = "schedule"
    db.commit()
    return campaign_out(db, campaign)


# ----------------------------------------------------------------------------- routes: schedule


@router.post("/campaigns/{campaign_id}/schedule")
def reschedule(campaign_id: int, payload: ScheduleIn, db: Session = Depends(get_db)) -> dict:
    campaign = _campaign(db, campaign_id)
    _require_idle(campaign)
    _require_stage(campaign, "schedule", "scheduled")
    campaign.timezone = _tz(payload.timezone)
    campaign.start_date = payload.start_date or scheduler.default_start(campaign.timezone)
    campaign.posts_per_week = payload.posts_per_week
    _replan(db, campaign)
    db.commit()
    return campaign_out(db, campaign)


@router.post("/campaigns/{campaign_id}/schedule/approve")
def approve_schedule(campaign_id: int, db: Session = Depends(get_db)) -> dict:
    campaign = _campaign(db, campaign_id)
    _require_idle(campaign)
    _require_stage(campaign, "schedule")
    missing = [p for p in _posts(db, campaign.id) if p.scheduled_at is None]
    if missing:
        raise HTTPException(status_code=400, detail="Every post needs a date and time.")
    campaign.stage = "scheduled"
    db.commit()
    return campaign_out(db, campaign)


@router.post("/campaigns/{campaign_id}/back")
def go_back(campaign_id: int, payload: BackIn, db: Session = Depends(get_db)) -> dict:
    campaign = _campaign(db, campaign_id)
    _require_idle(campaign)
    if payload.stage not in {"ideas", "posts", "schedule"} or STAGES.index(payload.stage) >= STAGES.index(campaign.stage):
        raise HTTPException(status_code=400, detail="You can only go back to an earlier step.")
    campaign.stage = payload.stage
    if payload.stage in {"ideas", "posts"}:
        for post in _posts(db, campaign.id):
            if post.status == "approved":
                post.status = "draft"
    db.commit()
    return campaign_out(db, campaign)


@router.post("/posts/{post_id}/posted")
def mark_posted(post_id: int, payload: PostedIn, db: Session = Depends(get_db)) -> dict:
    post = db.get(SocialPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    post.posted_at = utcnow() if payload.posted else None
    db.commit()
    return _post_out(post)


# ----------------------------------------------------------------------------- routes: reminders, calendar, export


def _scheduled_rows(db: Session, campaign_id: int | None = None) -> list[tuple[SocialPost, Campaign, Edition, PostIdea]]:
    stmt = (
        select(SocialPost, Campaign, Edition, PostIdea)
        .join(Campaign, Campaign.id == SocialPost.campaign_id)
        .join(Edition, Edition.id == Campaign.edition_id)
        .join(PostIdea, PostIdea.id == SocialPost.idea_id)
        .where(Campaign.stage == "scheduled", SocialPost.scheduled_at.is_not(None))
        .order_by(SocialPost.scheduled_at)
    )
    if campaign_id is not None:
        stmt = stmt.where(Campaign.id == campaign_id)
    return [tuple(row) for row in db.execute(stmt)]


def _row_out(post: SocialPost, campaign: Campaign, edition: Edition, idea: PostIdea) -> dict:
    data = _post_out(post)
    utc = scheduler.to_utc(post.scheduled_at, campaign.timezone)
    data.update(
        {
            "campaign_id": campaign.id,
            "edition_id": edition.id,
            "edition_title": edition.title,
            "idea_title": idea.title,
            "timezone": campaign.timezone,
            "scheduled_utc": utc.isoformat(),
        }
    )
    return data


@router.get("/schedule")
def all_scheduled(db: Session = Depends(get_db)) -> list[dict]:
    return [_row_out(*row) for row in _scheduled_rows(db)]


@router.get("/reminders")
def reminders(within_minutes: int = Query(default=60, ge=0, le=7 * 24 * 60), db: Session = Depends(get_db)) -> list[dict]:
    """Posts due within the window that are not marked as posted yet (overdue ones included)."""
    limit = datetime.now(timezone.utc) + timedelta(minutes=within_minutes)
    out = []
    for post, campaign, edition, idea in _scheduled_rows(db):
        if post.posted_at is None and scheduler.to_utc(post.scheduled_at, campaign.timezone) <= limit:
            out.append(_row_out(post, campaign, edition, idea))
    return out


PLATFORM_NAME = {"instagram": "Instagram", "linkedin": "LinkedIn", "x": "X", "tiktok": "TikTok"}


def _ics(rows, name: str, base_url: str) -> Response:
    events = []
    for post, campaign, edition, idea in rows:
        data = _post_out(post)
        media = data["video_url"] or data["image_url"]
        events.append(
            {
                "uid": f"post-{post.id}@content-hub",
                "start_utc": scheduler.to_utc(post.scheduled_at, campaign.timezone),
                "title": f"Post on {PLATFORM_NAME[post.channel]}: {idea.title[:60]}",
                "description": f"{data['full_text']}\n\nMedia: {base_url}{media}\nEdition: {edition.title}",
                "url": f"{base_url}{media}" if base_url else None,
            }
        )
    body = scheduler.ics_calendar(events, name)
    return Response(body, media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="posting-schedule.ics"'})


@router.get("/calendar.ics")
def calendar_all(base_url: str = "", db: Session = Depends(get_db)) -> Response:
    return _ics(_scheduled_rows(db), "Social posting schedule", base_url.rstrip("/"))


@router.get("/campaigns/{campaign_id}/calendar.ics")
def calendar_one(campaign_id: int, base_url: str = "", db: Session = Depends(get_db)) -> Response:
    campaign = _campaign(db, campaign_id)
    edition = db.get(Edition, campaign.edition_id)
    return _ics(_scheduled_rows(db, campaign_id), f"Posts: {edition.title}", base_url.rstrip("/"))


@router.get("/campaigns/{campaign_id}/export.zip")
def export_zip(campaign_id: int, db: Session = Depends(get_db)) -> Response:
    """Posting kit: every image/video, one text file per post, schedule.csv and the calendar."""
    campaign = _campaign(db, campaign_id)
    edition = db.get(Edition, campaign.edition_id)
    ideas = {i.id: i for i in _ideas(db, campaign.id)}
    buffer = BytesIO()
    rows = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for post in _posts(db, campaign.id):
            idea = ideas.get(post.idea_id)
            if idea is None:
                continue
            folder = f"{idea.position + 1:02d}-{''.join(c if c.isalnum() else '-' for c in idea.title.lower())[:40].strip('-')}"
            data = _post_out(post)
            media_name = ""
            for rel in (post.video_path, post.image_path):
                if rel and (STORAGE_DIR / rel).exists():
                    name = f"{folder}/{post.channel}{Path(rel).suffix}"
                    archive.write(STORAGE_DIR / rel, name)
                    media_name = media_name or name
            archive.writestr(f"{folder}/{post.channel}.txt", data["full_text"])
            when = post.scheduled_at
            rows.append(
                {
                    "date": when.date().isoformat() if when else "",
                    "time": when.strftime("%H:%M") if when else "",
                    "tz": campaign.timezone,
                    "platform": PLATFORM_NAME[post.channel],
                    "text": data["full_text"],
                    "media": media_name,
                    "idea": idea.title,
                }
            )
        rows.sort(key=lambda r: (r["date"], r["time"]))
        archive.writestr("schedule.csv", scheduler.schedule_csv(rows))
        if campaign.stage == "scheduled":
            archive.writestr("posting-schedule.ics", _ics(_scheduled_rows(db, campaign.id), edition.title, "").body.decode())
    safe = "".join(c if c.isalnum() else "-" for c in edition.title.lower()).strip("-")[:40] or "campaign"
    return Response(
        buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{safe}-posting-kit.zip"'},
    )


def delete_campaign_for_edition(db: Session, edition_id: int) -> None:
    """Used when an edition is deleted."""
    campaign = db.scalar(select(Campaign).where(Campaign.edition_id == edition_id))
    if campaign is not None:
        db.execute(delete(SocialPost).where(SocialPost.campaign_id == campaign.id))
        db.execute(delete(PostIdea).where(PostIdea.campaign_id == campaign.id))
        db.delete(campaign)
    db.execute(delete(SourcePage).where(SourcePage.edition_id == edition_id))
    db.flush()
    shutil.rmtree(STORAGE_DIR / "campaign" / str(edition_id), ignore_errors=True)
