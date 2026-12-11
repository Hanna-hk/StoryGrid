"""Thin AI provider layer.

Set ONE of these environment variables before starting the backend:

    ANTHROPIC_API_KEY=...      -> Claude (default model below, vision + JSON)
    OPENAI_API_KEY=...         -> OpenAI chat completions (vision + JSON)
    GEMINI_API_KEY=...         -> Google Gemini (OpenAI-compatible endpoint, vision + JSON)

Optional: CONTENT_HUB_AI_MODEL to override the model name.

With no key the app still works: it falls back to OCR + rules (see campaign_ai.py),
but it cannot translate and the copy is plainer. The UI shows which mode is active.
"""
from __future__ import annotations

import base64
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

ANTHROPIC_DEFAULT_MODEL = "claude-sonnet-5-5"
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"
TIMEOUT_SECONDS = int(os.environ.get("CONTENT_HUB_AI_TIMEOUT", "180"))


class AIError(Exception):
    pass


@dataclass
class ImagePart:
    data: bytes
    media_type: str = "image/jpeg"
    label: str = ""


def provider() -> tuple[str, str] | None:
    """(provider, model) or None when no key is configured."""
    model = os.environ.get("CONTENT_HUB_AI_MODEL", "").strip()
    if os.environ.get("ANTHROPIC_API_KEY", "").strip():
        return "anthropic", model or ANTHROPIC_DEFAULT_MODEL
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "openai", model or OPENAI_DEFAULT_MODEL
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "gemini", model or GEMINI_DEFAULT_MODEL
    return None


def status() -> dict:
    current = provider()
    if current is None:
        return {
            "enabled": False,
            "provider": None,
            "model": None,
            "note": "No AI key set: stories are found with OCR + rules and translated with a free translator "
            "(needs internet); captions are simpler. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, or GEMINI_API_KEY for the full AI version.",
        }
    return {"enabled": True, "provider": current[0], "model": current[1], "note": ""}


def _post(url: str, headers: dict, body: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"content-type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=ssl.create_default_context()) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise AIError(f"AI request failed ({exc.code}): {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise AIError(f"Could not reach the AI service: {exc}") from exc


def _extract_json(text: str) -> dict:
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise AIError("The AI answer did not contain JSON.")
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AIError("The AI answer was not valid JSON.") from exc
    if not isinstance(value, dict):
        raise AIError("The AI answer was not a JSON object.")
    return value


def complete_json(system: str, prompt: str, images: list[ImagePart] | None = None, max_tokens: int = 6000) -> dict:
    """Ask the configured model for a JSON object. Raises AIError; check provider() first."""
    current = provider()
    if current is None:
        raise AIError("No AI provider configured.")
    name, model = current
    images = images or []
    if name == "anthropic":
        content: list[dict] = []
        for image in images:
            if image.label:
                content.append({"type": "text", "text": image.label})
            content.append(
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": image.media_type, "data": base64.b64encode(image.data).decode()},
                }
            )
        content.append({"type": "text", "text": prompt})
        result = _post(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": os.environ["ANTHROPIC_API_KEY"].strip(), "anthropic-version": "2023-06-01"},
            {
                "model": model,
                "max_tokens": max_tokens,
                "system": system + "\nAnswer with one JSON object only, no prose.",
                "messages": [{"role": "user", "content": content}],
            },
        )
        text = "".join(part.get("text", "") for part in result.get("content", []) if part.get("type") == "text")
        return _extract_json(text)

    parts: list[dict] = []
    for image in images:
        if image.label:
            parts.append({"type": "text", "text": image.label})
        data_url = f"data:{image.media_type};base64,{base64.b64encode(image.data).decode()}"
        img_obj = {"url": data_url}
        if name == "openai":
            img_obj["detail"] = "high"
        parts.append({"type": "image_url", "image_url": img_obj})
    parts.append({"type": "text", "text": prompt})
    if name == "gemini":
        endpoint = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        api_key = os.environ["GEMINI_API_KEY"].strip()
    else:
        endpoint = "https://api.openai.com/v1/chat/completions"
        api_key = os.environ["OPENAI_API_KEY"].strip()
    result = _post(
        endpoint,
        {"authorization": f"Bearer {api_key}"},
        {
            "model": model,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system + "\nAnswer with one JSON object only."},
                {"role": "user", "content": parts},
            ],
        },
    )
    try:
        text = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIError("Unexpected answer from the AI service.") from exc
    return _extract_json(text or "")
