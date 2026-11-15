"""Generate new pictures and video clips for posts.

Pictures (CONTENT_HUB_IMAGE_PROVIDER=openai|pollinations|off, default: auto)
  * openai       - OpenAI GPT Image API; needs OPENAI_API_KEY (and OpenAI organisation verification).
                   Model via CONTENT_HUB_IMAGE_MODEL, default gpt-image-1-mini (cheapest).
  * pollinations - free, no key, needs internet. Anonymous use is rate limited (about 1 image / 15 s)
                   and may add a small watermark; register at pollinations.ai for more.
  auto = openai if OPENAI_API_KEY is set, otherwise pollinations.

Video clips (optional, CONTENT_HUB_VIDEO_PROVIDER=sora)
  * sora - OpenAI Sora video API (paid per second). Default model sora-2.
  Without it, TikTok videos are still generated: an animated edit of the article photos and
  generated pictures with text scenes (campaign_render.render_video).
"""
from __future__ import annotations

import base64
import json
import os
import random
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image

TIMEOUT = int(os.environ.get("CONTENT_HUB_IMAGE_TIMEOUT", "180"))
STYLE = (
    "Editorial photograph for a social media post. Realistic, natural light, high quality, "
    "authentic people and places. No text, no letters, no logos, no watermarks."
)


class GenerationError(Exception):
    pass


def image_provider() -> str | None:
    choice = os.environ.get("CONTENT_HUB_IMAGE_PROVIDER", "auto").strip().lower()
    if choice == "off":
        return None
    if choice == "openai" or (choice == "auto" and os.environ.get("OPENAI_API_KEY", "").strip()):
        return "openai"
    return "pollinations"


def video_provider() -> str | None:
    choice = os.environ.get("CONTENT_HUB_VIDEO_PROVIDER", "").strip().lower()
    if choice == "sora" and os.environ.get("OPENAI_API_KEY", "").strip():
        return "sora"
    return None


def status() -> dict:
    image = image_provider()
    names = {"openai": "OpenAI GPT Image", "pollinations": "Pollinations (free)", None: "off"}
    return {
        "images": names[image],
        "image_model": os.environ.get("CONTENT_HUB_IMAGE_MODEL", "gpt-image-1-mini") if image == "openai" else None,
        "video": "OpenAI Sora" if video_provider() else "Built-in animated video",
    }


def _request(url: str, data: bytes | None = None, headers: dict | None = None, method: str | None = None) -> bytes:
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT, context=ssl.create_default_context()) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise GenerationError(f"Image service answered {exc.code}: {exc.read().decode('utf-8', 'replace')[:300]}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GenerationError(f"Could not reach the image service: {exc}") from exc


def full_prompt(subject: str) -> str:
    return f"{subject.strip().rstrip('.')}. {STYLE}"


def generate_image(prompt: str, portrait: bool = True, seed: int | None = None) -> Image.Image:
    """Returns an RGB image (portrait 2:3 or landscape 3:2). Raises GenerationError."""
    provider = image_provider()
    if provider is None:
        raise GenerationError("Image generation is switched off (CONTENT_HUB_IMAGE_PROVIDER=off).")
    text = full_prompt(prompt)
    if provider == "openai":
        size = "1024x1536" if portrait else "1536x1024"
        body = json.dumps(
            {"model": os.environ.get("CONTENT_HUB_IMAGE_MODEL", "gpt-image-1-mini"), "prompt": text, "size": size, "n": 1}
        ).encode()
        raw = _request(
            "https://api.openai.com/v1/images/generations",
            body,
            {"content-type": "application/json", "authorization": f"Bearer {os.environ['OPENAI_API_KEY'].strip()}"},
        )
        try:
            data = base64.b64decode(json.loads(raw)["data"][0]["b64_json"])
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise GenerationError("Unexpected answer from the OpenAI image API.") from exc
    else:
        width, height = (1024, 1536) if portrait else (1536, 1024)
        query = urllib.parse.urlencode(
            {"width": width, "height": height, "seed": seed if seed is not None else random.randint(1, 10**6), "nologo": "true", "model": "flux"}
        )
        data = _request(f"https://image.pollinations.ai/prompt/{urllib.parse.quote(text)}?{query}", headers={"user-agent": "ContentHub/1.0"})
    try:
        image = Image.open(BytesIO(data))
        image.load()
    except Exception as exc:
        raise GenerationError("The image service did not return a picture.") from exc
    return image.convert("RGB")


def generate_video_clip(prompt: str, target: Path, seconds: int = 8) -> Path:
    """OpenAI Sora: create job -> poll -> download MP4. Raises GenerationError."""
    if video_provider() != "sora":
        raise GenerationError("AI video clips need CONTENT_HUB_VIDEO_PROVIDER=sora and OPENAI_API_KEY.")
    key = os.environ["OPENAI_API_KEY"].strip()
    auth = {"authorization": f"Bearer {key}"}
    body = json.dumps(
        {
            "model": os.environ.get("CONTENT_HUB_VIDEO_MODEL", "sora-2"),
            "prompt": full_prompt(prompt).replace("Editorial photograph", "Short vertical video clip, slow camera movement"),
            "seconds": str(seconds if seconds in (4, 8, 12) else 8),
            "size": "720x1280",
        }
    ).encode()
    job = json.loads(_request("https://api.openai.com/v1/videos", body, {**auth, "content-type": "application/json"}))
    video_id = job.get("id")
    if not video_id:
        raise GenerationError("Sora did not accept the job.")
    deadline = time.time() + 15 * 60
    while True:
        state = json.loads(_request(f"https://api.openai.com/v1/videos/{video_id}", headers=auth))
        status = state.get("status")
        if status == "completed":
            break
        if status == "failed":
            raise GenerationError(f"Sora could not make the video: {state.get('error') or 'failed'}")
        if time.time() > deadline:
            raise GenerationError("Sora took longer than 15 minutes.")
        time.sleep(8)
    target.write_bytes(_request(f"https://api.openai.com/v1/videos/{video_id}/content", headers=auth))
    return target
