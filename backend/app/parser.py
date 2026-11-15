import json
import re
from dataclasses import dataclass
from pathlib import Path


class ParserError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass
class BlockDraft:
    block_type: str
    content: str
    position: int


KEY_RE = re.compile(r"^(SECTION|HEADLINE|DECK|BYLINE|PULLQUOTE|BODY|CAPTION):\s*(.*)$")
TYPE_FOR_KEY = {
    "SECTION": "section",
    "HEADLINE": "headline",
    "DECK": "deck",
    "BYLINE": "byline",
    "PULLQUOTE": "pullquote",
    "BODY": "body",
    "CAPTION": "caption",
}


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def parse_text(text: str) -> list[BlockDraft]:
    lines = text.splitlines()
    drafts: list[BlockDraft] = []

    def add(block_type: str, content: str) -> None:
        cleaned = _clean(content)
        if cleaned:
            drafts.append(BlockDraft(block_type, cleaned, len(drafts)))

    index = 0
    while index < len(lines):
        match = KEY_RE.match(lines[index].strip())
        if not match:
            index += 1
            continue
        key, rest = match.group(1), match.group(2).strip()
        index += 1
        if key == "BODY":
            collected = [rest] if rest else []
            while index < len(lines) and not KEY_RE.match(lines[index].strip()):
                collected.append(lines[index])
                index += 1
            chunk = "\n".join(collected).strip()
            paragraphs = [part.strip() for part in re.split(r"\n\s*\n", chunk) if part.strip()]
            for paragraph in paragraphs:
                add("body", paragraph)
            continue
        if not rest:
            extra: list[str] = []
            while index < len(lines) and lines[index].strip() and not KEY_RE.match(lines[index].strip()):
                extra.append(lines[index].strip())
                index += 1
            rest = " ".join(extra)
        add(TYPE_FOR_KEY[key], rest)

    if drafts:
        return drafts
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    return [BlockDraft("body", _clean(paragraph), position) for position, paragraph in enumerate(paragraphs) if _clean(paragraph)]


def parse_json(data: bytes) -> list[BlockDraft]:
    try:
        payload = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ParserError("Metadata file is not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise ParserError("Metadata JSON must be an object of headline, body, and caption fields.")
    drafts: list[BlockDraft] = []

    def add(block_type: str, content: object) -> None:
        if content is None:
            return
        cleaned = _clean(str(content))
        if cleaned:
            drafts.append(BlockDraft(block_type, cleaned, len(drafts)))

    add("section", payload.get("section"))
    add("headline", payload.get("headline"))
    add("deck", payload.get("deck"))
    add("byline", payload.get("byline") or payload.get("author"))
    add("pullquote", payload.get("pullquote"))
    body = payload.get("body", [])
    if isinstance(body, str):
        parts = [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()]
    elif isinstance(body, list):
        parts = [str(part).strip() for part in body if str(part).strip()]
    else:
        raise ParserError("Body must be a string or a list of strings.")
    for part in parts:
        add("body", part)
    captions = payload.get("captions", [])
    if isinstance(captions, str):
        captions = [captions]
    if captions is None:
        captions = []
    if not isinstance(captions, list):
        raise ParserError("Captions must be a string or a list of strings.")
    for caption in captions:
        add("caption", caption)
    return drafts


def parse_layout(filename: str, data: bytes) -> list[BlockDraft]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".json":
        return parse_json(data)
    if suffix in {".txt", ".md"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ParserError(f"{Path(filename).name} must be UTF-8 text.") from exc
        return parse_text(text)
    return []
