"""Single-source publishing: turns one edition's content blocks into every channel output."""
import json
import os
import re
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.copywrite import Story, instagram_caption, linkedin_post, newsletter_plain, x_post
from app.database import STORAGE_DIR, public_url, relative_storage
from app.exporters.context import ImageRef, RenderContext
from app.exporters.newsletter import render_newsletter
from app.exporters.print_pdf import render_print
from app.exporters.social import render_social
from app.models import Asset, Brand, ChannelOutput, ContentBlock, Edition, Project
from app.templates_catalog import CHANNEL_IDS

PUBLIC_BASE_URL = os.environ.get("CONTENT_HUB_PUBLIC_URL", "")
SOCIAL_COPY = {"instagram": instagram_caption, "linkedin": linkedin_post, "x": x_post}


def build_story(edition: Edition, brand: Brand, blocks: list[ContentBlock]) -> Story:
    def first(kind: str) -> str:
        return next((block.content for block in blocks if block.block_type == kind), "")

    def every(kind: str) -> list[str]:
        return [block.content for block in blocks if block.block_type == kind]

    return Story(
        template_id=edition.template_id,
        brand_name=brand.name,
        issue_label=edition.issue_label,
        section=first("section"),
        headline=first("headline") or edition.title,
        deck=first("deck"),
        byline=first("byline"),
        pullquote=first("pullquote"),
        paragraphs=every("body"),
        captions=every("caption"),
    )


def _context(edition: Edition, brand: Brand, blocks: list[ContentBlock], assets: list[Asset]) -> RenderContext:
    images: list[ImageRef] = []
    for asset in assets:
        if asset.kind != "image" or not asset.web_path:
            continue
        path = STORAGE_DIR / asset.web_path
        if not path.exists():
            continue
        images.append(
            ImageRef(
                path=path,
                url=public_url(asset.web_path) or "",
                filename=asset.filename,
                width=asset.width or 1200,
                height=asset.height or 800,
                color_space=asset.color_space,
            )
        )
    logo_path = (STORAGE_DIR / brand.logo_path) if brand.logo_path else None
    if logo_path is not None and not logo_path.exists():
        logo_path = None
    return RenderContext(
        story=build_story(edition, brand, blocks),
        primary=brand.primary_color,
        secondary=brand.secondary_color,
        accent=brand.accent_color,
        heading_font=brand.heading_font,
        body_font=brand.body_font,
        logo_path=logo_path,
        logo_url=public_url(brand.logo_path) if logo_path else None,
        images=images,
    )


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "issue"


def generate_outputs(db: Session, edition: Edition, channels: list[str]) -> list[ChannelOutput]:
    requested = set(channels)
    unknown = sorted(requested - set(CHANNEL_IDS))
    if unknown:
        raise HTTPException(status_code=400, detail="Unknown channel: " + ", ".join(unknown) + ".")
    project = db.get(Project, edition.project_id)
    brand = db.get(Brand, project.brand_id) if project else None
    if project is None or brand is None:
        raise HTTPException(status_code=404, detail="Project or brand missing for this issue.")
    blocks = list(
        db.scalars(
            select(ContentBlock).where(ContentBlock.edition_id == edition.id).order_by(ContentBlock.position, ContentBlock.id)
        )
    )
    assets = list(db.scalars(select(Asset).where(Asset.edition_id == edition.id).order_by(Asset.id)))
    ctx = _context(edition, brand, blocks, assets)
    story = ctx.story

    folder = STORAGE_DIR / "exports" / str(edition.id)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    base = _slug(edition.title)

    built: list[tuple[str, Path, str, dict]] = []
    try:
        for channel in (c for c in CHANNEL_IDS if c in requested):
            if channel == "print":
                path = folder / f"{base}-print-{stamp}.pdf"
                meta = render_print(path, ctx)
                copy = "\n\n".join(part for part in [story.headline, story.deck, *story.paragraphs] if part)
            elif channel == "newsletter":
                path = folder / f"{base}-newsletter-{stamp}.html"
                meta = render_newsletter(path, ctx, PUBLIC_BASE_URL)
                copy = newsletter_plain(story)
            else:
                path = folder / f"{base}-{channel}-{stamp}.png"
                copy = SOCIAL_COPY[channel](story)
                meta = render_social(channel, path, ctx, copy)
            built.append((channel, path, copy, meta))
    except Exception as exc:
        for _, path, _, _ in built:
            path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Could not build the {channel} output: {exc}") from exc

    created: list[ChannelOutput] = []
    for channel, path, copy, meta in built:
        for old in db.scalars(
            select(ChannelOutput).where(ChannelOutput.edition_id == edition.id, ChannelOutput.channel == channel)
        ):
            (STORAGE_DIR / old.file_path).unlink(missing_ok=True)
            db.delete(old)
        output = ChannelOutput(
            edition_id=edition.id,
            channel=channel,
            template_id=edition.template_id,
            file_path=relative_storage(path),
            copy_text=copy,
            meta_json=json.dumps(meta),
        )
        db.add(output)
        created.append(output)
    db.flush()
    return created


def _stamp() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y%m%d%H%M%S%f")
