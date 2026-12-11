"""Send finished posts (caption + picture or video) to a Discord channel through a webhook.

Setup: Discord channel > Edit Channel > Integrations > Webhooks > New Webhook > Copy Webhook URL, then set
DISCORD_WEBHOOK_URL on the server. The URL is a secret: anyone who has it can post in that channel.
"""
from __future__ import annotations

import json
import mimetypes
import os
import time
from pathlib import Path

import requests

CHANNEL_LABEL = {"instagram": "Instagram", "linkedin": "LinkedIn", "x": "X", "tiktok": "TikTok"}
MAX_CONTENT = 2000  # Discord's limit for the text of one message
MAX_FILES = 10


class DiscordError(Exception):
    pass


def webhook_url() -> str:
    return os.environ.get("DISCORD_WEBHOOK_URL", "").strip().strip("\"'")


def is_configured() -> bool:
    return bool(webhook_url())


def not_configured_message() -> str:
    return (
        "Discord is not connected. In Discord open the channel, choose Edit Channel > Integrations > Webhooks > New Webhook > "
        "Copy Webhook URL, then set it as DISCORD_WEBHOOK_URL on the server (see .env.example) and restart."
    )


def max_upload_bytes() -> int:
    # Conservative default: Discord's upload limit for webhooks depends on the server's boost level.
    try:
        return int(float(os.environ.get("DISCORD_MAX_UPLOAD_MB", "8")) * 1024 * 1024)
    except ValueError:
        return 8 * 1024 * 1024


def send_delay() -> float:
    try:
        return max(0.0, float(os.environ.get("DISCORD_SEND_DELAY", "1.0")))
    except ValueError:
        return 1.0


def build_content(channel: str, title: str, full_text: str, notes: list[str]) -> str:
    head = f"**{CHANNEL_LABEL.get(channel, channel)}** · {title}".strip()
    tail = ("\n" + "\n".join(f"_{n}_" for n in notes)) if notes else ""
    room = MAX_CONTENT - len(head) - len(tail) - 4
    body = full_text.strip()
    if len(body) > room:
        body = body[: max(0, room - 1)].rstrip() + "…"
    return f"{head}\n\n{body}{tail}".strip()[:MAX_CONTENT]


def pick_files(paths: list[Path | None]) -> tuple[list[Path], list[str]]:
    """Files that exist and fit Discord's size limit, and a note for each one that had to be left out."""
    limit = max_upload_bytes()
    keep: list[Path] = []
    notes: list[str] = []
    total = 0
    for path in paths:
        if path is None or not path.is_file():
            continue
        size = path.stat().st_size
        if size > limit or (keep and total + size > limit):
            notes.append(f"{path.name} is {size / 1048576:.1f} MB, too large to attach here. Download it from the app.")
        elif len(keep) < MAX_FILES:
            keep.append(path)
            total += size
    return keep, notes


def _post(url: str, content: str, files: list[Path], username: str) -> requests.Response:
    payload = {"content": content, "username": username[:80], "allowed_mentions": {"parse": []}}  # captions can never ping @everyone
    if not files:
        try:
            return requests.post(url, params={"wait": "true"}, json=payload, timeout=60)
        except requests.RequestException as exc:
            raise DiscordError(f"Could not reach Discord: {exc}") from exc
    handles = []
    try:
        multipart = []
        for index, path in enumerate(files):
            handle = path.open("rb")
            handles.append(handle)
            multipart.append((f"files[{index}]", (path.name, handle, mimetypes.guess_type(path.name)[0] or "application/octet-stream")))
        return requests.post(url, params={"wait": "true"}, data={"payload_json": json.dumps(payload)}, files=multipart, timeout=90)
    except requests.RequestException as exc:
        raise DiscordError(f"Could not reach Discord: {exc}") from exc
    finally:
        for handle in handles:
            handle.close()


def send(content: str, files: list[Path] | None = None, username: str = "Kleiner & Bold") -> None:
    url = webhook_url()
    if not url:
        raise DiscordError(not_configured_message())
    if not url.startswith(("https://", "http://")):
        raise DiscordError("DISCORD_WEBHOOK_URL must be the full web address that Discord gave you.")
    files = files or []
    response = _post(url, content, files, username)
    if response.status_code == 429:  # rate limited: wait the time Discord asks for, once
        try:
            wait = float(response.json().get("retry_after", 2))
        except (ValueError, AttributeError):
            wait = 2.0
        if wait > 15:
            raise DiscordError(f"Discord asked us to slow down. Try again in {int(wait)} seconds.")
        time.sleep(wait + 0.2)
        response = _post(url, content, files, username)
    if response.status_code in (200, 204):
        return
    if response.status_code in (401, 404):
        raise DiscordError("Discord does not accept this webhook. It may have been deleted. Create a new one and update DISCORD_WEBHOOK_URL.")
    if response.status_code == 413:
        raise DiscordError("Discord rejected the files as too large. Lower DISCORD_MAX_UPLOAD_MB or download the files from the app.")
    if response.status_code == 429:
        raise DiscordError("Discord is still rate limiting this webhook. Wait a minute and try again.")
    detail = ""
    try:
        detail = str(response.json().get("message", ""))
    except ValueError:
        pass
    raise DiscordError(f"Discord answered {response.status_code}. {detail}".strip())
