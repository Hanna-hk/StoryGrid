"""InDesign support.

.indd is a closed binary format that only InDesign can open, so we ask for an export.
.idml (File > Save As > InDesign Markup) is a zip of XML that we can read directly.
"""
from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET

from app.parser import BlockDraft, ParserError

INDD_MESSAGE = (
    "{name} is an InDesign working file (.indd), which only InDesign can open. "
    "In InDesign use File > Export > Adobe PDF (Print), or File > Save As > InDesign Markup (IDML), "
    "and upload that file instead."
)


def read_idml_stories(filename: str, data: bytes) -> list[str]:
    """Return the text of each story, largest stories first is NOT applied: document order is kept."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ParserError(f"{filename} is not a valid IDML file.") from exc
    stories: list[str] = []
    with archive:
        names = sorted(n for n in archive.namelist() if n.startswith("Stories/") and n.endswith(".xml"))
        for name in names:
            try:
                root = ET.fromstring(archive.read(name))
            except ET.ParseError:
                continue
            paragraphs: list[str] = []
            for para in root.iter("ParagraphStyleRange"):
                text = "".join(node.text or "" for node in para.iter("Content"))
                text = re.sub(r"\s+", " ", text).strip()
                if text:
                    paragraphs.append(text)
            story = "\n\n".join(paragraphs).strip()
            if len(story) >= 40:
                stories.append(story)
    if not stories:
        raise ParserError(f"{filename} contains no readable text stories.")
    return stories


def idml_to_drafts(filename: str, data: bytes) -> list[BlockDraft]:
    """Turn the biggest IDML story into headline + body blocks for the existing print/newsletter flow."""
    stories = read_idml_stories(filename, data)
    main = max(stories, key=len)
    paragraphs = [p for p in main.split("\n\n") if p.strip()]
    drafts: list[BlockDraft] = []
    if paragraphs and len(paragraphs[0]) <= 120:
        drafts.append(BlockDraft("headline", paragraphs.pop(0), 0))
    for paragraph in paragraphs:
        drafts.append(BlockDraft("body", paragraph, len(drafts)))
    return drafts
