"""Buttons in the app: send one post, or every post of a campaign, to the Discord channel."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import discord
from app.campaign_ai import CHANNELS
from app.database import STORAGE_DIR, get_db
from app.models import Campaign, Edition, PostIdea, SocialPost

router = APIRouter(prefix="/api", tags=["discord"])


def _full_text(post: SocialPost) -> str:
    tags = json.loads(post.hashtags_json or "[]")
    return (post.caption + ("\n\n" + " ".join(tags) if tags else "")).strip()


def _deliver(post: SocialPost, idea: PostIdea | None) -> list[str]:
    """Send one post. Returns the notes about files that could not be attached."""
    files, notes = discord.pick_files([
        STORAGE_DIR / post.image_path if post.image_path else None,
        STORAGE_DIR / post.video_path if post.video_path else None,
    ])
    content = discord.build_content(post.channel, idea.title if idea else "", _full_text(post), notes)
    discord.send(content, files)
    return notes


def _require() -> None:
    if not discord.is_configured():
        raise HTTPException(status_code=409, detail=discord.not_configured_message())


@router.get("/discord/status")
def status() -> dict:
    return {"connected": discord.is_configured()}


@router.post("/posts/{post_id}/discord")
def send_post(post_id: int, db: Session = Depends(get_db)) -> dict:
    _require()
    post = db.get(SocialPost, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")
    idea = db.get(PostIdea, post.idea_id)
    try:
        notes = _deliver(post, idea)
    except discord.DiscordError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"sent": 1, "failed": [], "notes": notes}


class CampaignSendIn(BaseModel):
    only_approved: bool = False


@router.post("/campaigns/{campaign_id}/discord")
def send_campaign(campaign_id: int, payload: CampaignSendIn | None = None, db: Session = Depends(get_db)) -> dict:
    _require()
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    only_approved = bool(payload and payload.only_approved)
    rows = db.execute(
        select(SocialPost, PostIdea).join(PostIdea, PostIdea.id == SocialPost.idea_id)
        .where(SocialPost.campaign_id == campaign.id, PostIdea.status == "approved")
        .order_by(PostIdea.position, SocialPost.id)
    ).all()
    order = {c: i for i, c in enumerate(CHANNELS)}
    rows = sorted(rows, key=lambda r: (r[1].position, order.get(r[0].channel, 9)))
    if only_approved:
        rows = [r for r in rows if r[0].status == "approved"]
    if not rows:
        raise HTTPException(status_code=409, detail="There are no posts to send yet.")
    edition = db.get(Edition, campaign.edition_id)
    edition_title = edition.title if edition else "Campaign"
    try:
        discord.send(f"**New posts from {edition_title}** · {len(rows)} post{'s' if len(rows) != 1 else ''} below")
    except discord.DiscordError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    sent, failed, notes = 0, [], []
    for post, idea in rows:
        time.sleep(discord.send_delay())
        try:
            notes += _deliver(post, idea)
            sent += 1
        except discord.DiscordError as exc:
            failed.append({"post_id": post.id, "channel": post.channel, "error": str(exc)})
    return {"sent": sent, "failed": failed, "notes": notes}
