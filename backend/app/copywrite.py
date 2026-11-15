import re
from dataclasses import dataclass


@dataclass
class Story:
    template_id: str
    brand_name: str
    issue_label: str
    section: str
    headline: str
    deck: str
    byline: str
    pullquote: str
    paragraphs: list[str]
    captions: list[str]


def trim(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    if limit <= 3:
        return text[:limit]
    cut = text[: limit - 3]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + "..."


def hashtag(phrase: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", phrase)
    if not parts:
        return ""
    token = "".join(part[:1].upper() + part[1:] for part in parts)
    return f"#{token}"


def lead_and_support(story: Story) -> tuple[str, str]:
    if story.template_id == "interview" and story.pullquote:
        return story.pullquote, story.headline
    if story.template_id == "news-brief" and story.deck:
        return story.deck, story.headline
    return story.headline, story.deck


def newsletter_paragraphs(story: Story) -> list[str]:
    if story.template_id == "news-brief":
        return story.paragraphs[:2]
    return list(story.paragraphs)


def instagram_caption(story: Story) -> str:
    lead, support = lead_and_support(story)
    lines = []
    if lead:
        lines.append(lead)
    if support and support != lead:
        lines.append(support)
    tags = [tag for tag in (hashtag(story.section), hashtag(story.brand_name)) if tag]
    text = "\n\n".join(lines)
    if tags:
        text = f"{text}\n\n{' '.join(tags)}".strip()
    return trim(text, 300)


def linkedin_post(story: Story) -> str:
    bits = [story.headline, story.deck]
    if story.paragraphs:
        bits.append(story.paragraphs[0])
    text = "\n\n".join(bit for bit in bits if bit)
    return trim(text, 700)


def x_post(story: Story) -> str:
    if story.template_id == "interview" and story.pullquote:
        lead = story.pullquote
    elif story.template_id == "news-brief" and story.deck:
        lead = story.deck
    elif story.deck:
        lead = f"{story.headline} - {story.deck}"
    else:
        lead = story.headline
    suffix = f" ({story.issue_label})" if story.issue_label else ""
    return trim(f"{lead}{suffix}", 280)


def newsletter_plain(story: Story) -> str:
    lines = [story.brand_name, story.issue_label, ""]
    if story.section:
        lines.append(story.section.upper())
    lines.extend([story.headline, ""])
    if story.deck:
        lines.extend([story.deck, ""])
    if story.byline:
        lines.extend([story.byline, ""])
    if story.pullquote and story.template_id in {"cover-story", "interview"}:
        lines.extend([story.pullquote, ""])
    lines.extend(newsletter_paragraphs(story))
    if story.template_id == "news-brief" and len(story.paragraphs) > 2:
        lines.extend(["", "The rest of this story stays in the print edition."])
    if story.captions:
        lines.extend(["", story.captions[0]])
    return "\n".join(lines).strip()
