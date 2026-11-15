"""Steps 2 and 3: decide what is worth posting, then write the posts.

The posts are standalone digital content. Each one carries the complete story (all key facts,
names, numbers and quotes) so nobody needs the original publication, and none of them point back
to a magazine, issue, or page.

Every function has two paths:
  * AI path (ANTHROPIC_API_KEY / OPENAI_API_KEY set): the model reads the page images/text,
    translates to English, picks stories and writes platform-specific copy.
  * Offline path: headings + OCR text + rules. Works without internet, but cannot translate.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app import ai
from app.translate import TranslationError, detect_language, ensure_english, looks_english
from app.campaign_source import page_image_bytes
from app.copywrite import hashtag, trim
from app.models import SourcePage

CHANNELS = ["instagram", "linkedin", "x", "tiktok"]

STANDALONE_RULES = (
    "The post must stand completely on its own and contain the whole story: every key fact, name, number, "
    "date and quote that matters, so the reader never needs the original publication. "
    "NEVER mention or hint at a magazine, issue, edition, brochure, print, PDF, page numbers, or phrases like "
    "'read more in', 'in our latest issue', 'full story inside' or 'link to the article'. "
    "Write as if this were original digital content published today."
)

CHANNEL_RULES = {
    "instagram": (
        "Instagram feed post (4:5 visual). The caption IS the article: tell the complete story. "
        "First line: a scroll-stopping hook (within the first ~125 chars before truncation). "
        "Then 4-8 short paragraphs in full sentences with line breaks for readability, covering all key facts. "
        "End with ONE native engagement CTA (e.g. 'Save this for later', 'Tag someone who needs to see this'). "
        "Aim for 1200-2000 chars (hard max 2200 including hashtags). 5-8 relevant hashtags. "
        "1-2 emojis max, only if on-brand."
    ),
    "linkedin": (
        "LinkedIn thought-leadership post. A complete professional write-up of the topic. "
        "Structure: a sharp hook line, then 5-9 short scannable paragraphs or bullet points with the concrete facts, "
        "figures, names and quotes, a clear takeaway, and a closing discussion question. "
        "Present this as original digital expertise. Aim for 1800-2800 chars (hard max 3000). 3 relevant industry hashtags."
    ),
    "x": (
        "X (Twitter) THREAD. 'caption' is the first post: the sharpest hook or surprising fact, standalone. "
        "Caption + hashtags together MUST be <= 270 characters. 1-2 hashtags. "
        "'thread' carries the REST of the story, one idea per post, 3-8 posts, each <= 260 characters, "
        "full sentences with concrete facts. Do not number the posts (numbering is added automatically) "
        "and put no hashtags in them. The last post ends with a native CTA (e.g. 'Repost if this was useful')."
    ),
    "tiktok": (
        "TikTok 9:16 short video script & caption. Caption: casual and intriguing, delivers the main facts in 3-6 short "
        "sentences, max 900 chars, 3-5 hashtags. "
        "Also give 'slides': 5-9 on-screen text lines (max 80 chars each) that tell the COMPLETE story in order: "
        "hook -> every key fact -> payoff -> native engagement CTA (e.g., 'Comment your thoughts')."
    ),
}

CAPTION_LIMITS = {"instagram": 2200, "linkedin": 3000, "x": 280, "tiktok": 2200}
# What we actually allow the caption itself to use (leaves room for hashtags the renderer appends).
SOFT_LIMITS = {"instagram": 2000, "linkedin": 2800, "x": 280, "tiktok": 1000}
NATIVE_CTA = {
    "instagram": "Save this for later and share it with someone who should know.",
    "linkedin": "What is your take? Share your thoughts in the comments.",
    "x": "Repost if this was useful.",
    "tiktok": "Comment your thoughts",
}
MAX_IDEAS = 12
MAX_THREAD = 9


@dataclass
class IdeaDraft:
    title: str
    angle: str
    why: str = ""
    pages: list[int] = field(default_factory=list)
    image_page: int | None = None
    photo_box: list[float] | None = None
    facts: list[str] = field(default_factory=list)
    image_prompt: str = ""
    story: str = ""  # complete English retelling of the story; the posts are written from this


@dataclass
class PostDraft:
    headline: str
    subline: str
    caption: str
    hashtags: list[str]
    slides: list[str] = field(default_factory=list)
    thread: list[str] = field(default_factory=list)  # X only: posts after the first (caption)


@dataclass
class IdeasResult:
    ideas: list[IdeaDraft]
    language: str
    translated: bool
    engine: str


# ----------------------------------------------------------------------------- text helpers

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
REFERENCE_PATTERNS = [
    re.compile(
        r"\b(read|find|see|get|learn|discover|explore|continue)\b[^.!?\n]*"
        r"\b(full story|full article|more|details|the rest)\b[^.!?\n]*"
        r"\b(in|on|inside|via|at)\b[^.!?\n]*\b(issue|magazine|edition|print|brochure|publication|booklet)\b",
        re.I,
    ),
    re.compile(r"\b(latest|current|new|this|next|our)\s+(issue|edition|magazine)\b", re.I),
    re.compile(r"\b(in|from|inside|via)\s+(the\s+|our\s+|this\s+)?(issue|edition|magazine|brochure|booklet|print edition|printed edition)\b", re.I),
    re.compile(r"\b(on|see)\s+pages?\s+\d+", re.I),
    re.compile(r"\bfull (story|article|interview|report)\b[^.!?\n]*\b(inside|available in|in print)\b", re.I),
]


def _is_reference(sentence: str) -> bool:
    return any(p.search(sentence) for p in REFERENCE_PATTERNS)


def strip_references(text: str) -> str:
    """Remove sentences that point back to the magazine/issue/page. Returns "" if nothing else is left."""
    if not text:
        return text
    lines: list[str] = []
    for line in text.split("\n"):
        if not line.strip():
            lines.append(line)
            continue
        kept = [s for s in SENTENCE_SPLIT.split(line) if not _is_reference(s)]
        if kept:
            lines.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _trim_sentence(text: str, limit: int) -> str:
    """Shorten to `limit` at a sentence boundary so the story never ends mid-sentence."""
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    ends = [cut.rfind(mark) for mark in (". ", "! ", "? ", ".\n", "!\n", "?\n")]
    if cut.endswith((".", "!", "?")):
        ends.append(len(cut) - 1)
    end = max(ends)
    if end >= limit * 0.5:
        return cut[: end + 1].rstrip()
    return trim(text, limit)


def _pack(paragraphs: list[str], budget: int) -> list[str]:
    """Keep whole paragraphs while they fit in `budget` characters."""
    out: list[str] = []
    used = 0
    for paragraph in paragraphs:
        cost = len(paragraph) + 2
        if used + cost > budget:
            break
        out.append(paragraph)
        used += cost
    return out


def _paragraphs(sentences: list[str], per: int) -> list[str]:
    return [" ".join(sentences[i : i + per]) for i in range(0, len(sentences), per)]


def _short_line(text: str, limit: int = 80) -> str:
    """One on-screen line: the whole sentence if it fits, else its first clause, else a word-boundary trim."""
    text = text.strip()
    if len(text) <= limit:
        return text
    clause = re.split(r"[,;:]\s|\s(?:because|when|while|which|and)\s", text, maxsplit=1)[0].rstrip(" ,;:")
    if 25 <= len(clause) <= limit:
        return clause + ("." if not clause.endswith((".", "!", "?")) else "")
    return trim(text, limit)


def _join_limit(sentences: list[str], limit: int) -> str:
    out: list[str] = []
    used = 0
    for sentence in sentences:
        if used + len(sentence) + 1 > limit:
            break
        out.append(sentence)
        used += len(sentence) + 1
    return " ".join(out)


# ----------------------------------------------------------------------------- helpers


def _pages_payload(pages: list[SourcePage], focus: set[int] | None = None, max_images: int = 40):
    """Text for pages that have text, images for pages that do not (scans, photos)."""
    images: list[ai.ImagePart] = []
    texts: list[str] = []
    limit = 9000 if focus else 5000  # full stories need the full text
    for page in pages:
        if focus and page.page_no not in focus:
            continue
        if page.text and page.text_source == "embedded":
            texts.append(f"[PAGE {page.page_no} | {page.label}]\n{page.text[:limit]}")
        elif len(images) < max_images:
            data = page_image_bytes(page, 1100 if focus else 900)
            if data:
                images.append(ai.ImagePart(data, label=f"[PAGE {page.page_no} | {page.label}]"))
        elif page.text:
            texts.append(f"[PAGE {page.page_no} | {page.label} | OCR]\n{page.text[:limit // 2]}")
    return images, "\n\n".join(texts)


def _brand_context(brand_name: str, voice: str, issue: str = "") -> str:
    # `issue` is accepted for compatibility but deliberately not shown to the model:
    # naming the publication invites posts that point back to it.
    return f"Brand/account: {brand_name}. Brand voice: {voice or 'clear, warm, credible, no hype'}."


def _as_idea(item: dict, valid_pages: set[int]) -> IdeaDraft | None:
    title = str(item.get("title", "")).strip()
    if not title:
        return None
    pages = [int(p) for p in item.get("pages", []) if str(p).isdigit() and int(p) in valid_pages]
    image_page = item.get("image_page")
    image_page = int(image_page) if str(image_page).isdigit() and int(image_page) in valid_pages else (pages[0] if pages else None)
    box = item.get("photo_box")
    if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
        box = None
    else:
        x0, y0, x1, y1 = (max(0.0, min(1.0, float(v))) for v in box)
        box = [x0, y0, x1, y1] if (x1 - x0) * (y1 - y0) >= 0.06 and x1 > x0 and y1 > y0 else None
    facts = [str(f).strip() for f in item.get("facts", []) if str(f).strip()][:15]
    return IdeaDraft(
        title=trim(title, 120),
        angle=str(item.get("angle", "")).strip(),
        why=str(item.get("why", "")).strip(),
        pages=pages,
        image_page=image_page,
        photo_box=box,
        facts=facts,
        image_prompt=str(item.get("image_prompt", "")).strip(),
        story=strip_references(str(item.get("story", "")).strip()),
    )


def english_idea(idea: IdeaDraft, source: str = "") -> IdeaDraft:
    """Translate every text field of an idea to English (no-op when it already is)."""
    fields = [idea.title, idea.angle, idea.why, idea.image_prompt, idea.story, *idea.facts]
    out = ensure_english(fields, source)
    idea.title, idea.angle, idea.why, idea.image_prompt, idea.story = out[:5]
    idea.facts = out[5:]
    if not idea.image_prompt:
        idea.image_prompt = f"{idea.title}. {idea.angle}".strip()
    return idea


def english_post(post: "PostDraft") -> "PostDraft":
    """Safety net for AI output: anything that is not English is translated."""
    parts = [post.headline, post.subline, post.caption, *post.slides, *post.thread]
    if looks_english(" ".join(parts)):
        return post
    out = ensure_english(parts)
    post.headline, post.subline, post.caption = out[0], out[1], out[2]
    slide_count = len(post.slides)
    post.slides = out[3 : 3 + slide_count]
    post.thread = out[3 + slide_count :]
    post.hashtags = ["#" + re.sub(r"[^\w]", "", t) for t in ensure_english([h.lstrip("#") for h in post.hashtags])]
    return post


IDEA_SCHEMA = """{
  "source_language": "ISO code of the source, e.g. de",
  "ideas": [
    {
      "title": "English working title, max 70 chars",
      "angle": "1-2 English sentences: what the post tells the audience",
      "why": "1 sentence: why this is worth posting (news value, people, numbers, visuals)",
      "pages": [page numbers the story comes from],
      "image_page": page number with the best picture for the post,
      "photo_box": [x0, y0, x1, y1] fractions 0-1 of the best photo on image_page, or null if no clear photo,
      "story": "COMPLETE English retelling of the story, 150-400 words: every key point, name, number, date and quote, in logical order, faithful to the source. No mention of the magazine, issue or page numbers.",
      "facts": ["6-15 English facts, numbers, names or short quotes, translated faithfully"],
      "image_prompt": "English description of a NEW picture an image generator should create for this post: concrete scene, people/objects, setting, mood. No text in the image."
    }
  ]
}"""


# ----------------------------------------------------------------------------- ideas


def propose_ideas(
    pages: list[SourcePage],
    count: int | None,
    brand_name: str,
    voice: str,
    issue: str,
    feedback: str = "",
    keep: list[str] | None = None,
) -> IdeasResult:
    if ai.provider() is not None:
        return _ai_ideas(pages, count, brand_name, voice, issue, feedback, keep or [])
    return _offline_ideas(pages, count)


def _ai_ideas(pages, count, brand_name, voice, issue, feedback, keep) -> IdeasResult:
    images, text = _pages_payload(pages)
    how_many = (
        f"Propose exactly {count} ideas."
        if count
        else "Decide yourself how many ideas are genuinely worth posting (usually 3-8 for a magazine, 1-3 for a single article or a few photos)."
    )
    extra = ""
    if keep:
        extra += "\nThese ideas are already accepted, do NOT repeat them: " + "; ".join(keep)
    if feedback:
        extra += f"\nFeedback from the client on the previous proposal (follow it): {feedback}"
    system = (
        "You are the social media editor of a company or university. You turn existing print media "
        "(magazines, brochures, PDFs, photos) into standalone digital content. All output must be in English, "
        "translated faithfully from the source; never invent facts, names or numbers. "
        + STANDALONE_RULES
    )
    prompt = (
        f"{_brand_context(brand_name, voice)}\n\n"
        "Read the source pages (images and/or text above and below). Skip covers, tables of contents, imprints and ads "
        "unless they hold real news. Each idea should be ONE story or topic that works as a stand-alone post across "
        "Instagram, LinkedIn, X and TikTok. For every idea capture the WHOLE story in 'story' and 'facts': "
        f"do not summarise it down to a teaser. {how_many}{extra}\n\n"
        f"Return JSON exactly in this shape:\n{IDEA_SCHEMA}\n\nSOURCE TEXT:\n{text or '(only page images)'}"
    )
    result = ai.complete_json(system, prompt, images)
    valid = {p.page_no for p in pages}
    ideas = [idea for item in result.get("ideas", []) if isinstance(item, dict) and (idea := _as_idea(item, valid))]
    if not ideas:
        raise ai.AIError("The AI did not return any post ideas.")
    if count:
        ideas = ideas[:count]
    language = str(result.get("source_language", "")).lower()[:8]
    ideas = [english_idea(idea) for idea in ideas[:MAX_IDEAS]]  # in case the model slipped into German
    name, model = ai.provider()  # type: ignore[misc]
    return IdeasResult(ideas, language, True, f"{name}:{model}")


WORD = re.compile(r"^[\"'„“»«(]*[A-Za-zÄÖÜäöüßéèà][A-Za-zÄÖÜäöüßéèà\-*]*[.,;:!?\"'“”«»)]*$")


def _good_sentence(sentence: str) -> bool:
    """Drop OCR debris: fragments, column mix-ups, broken words."""
    words = sentence.split()
    if len(words) < 6 or len(sentence) > 280:
        return False
    if not sentence[0].isupper() and not sentence[0].isdigit() and sentence[0] not in "\"„“»":
        return False
    clean = sum(1 for w in words if WORD.match(w) or re.match(r"^[\d.,%€$]+[A-Za-z%€]*[.,;:]?$", w))
    return clean / len(words) >= 0.85 and not re.search(r"[=|~_{}<>\\]", sentence)


def _sentences(text: str) -> list[str]:
    parts = SENTENCE_SPLIT.split(text)
    return [p.strip() for p in parts if _good_sentence(p.strip()) and not _is_reference(p)]


def _offline_ideas(pages: list[SourcePage], count: int | None) -> IdeasResult:
    """Group pages into stories using big headings, rank by amount of content."""
    stories: list[dict] = []
    for page in pages:
        strong = page.heading and 6 <= len(page.heading) <= 140 and page.heading_score >= 1.6
        if page.origin == "image":
            stories.append({"title": "", "pages": [page], "photo": True})
        elif strong or not stories or stories[-1].get("photo"):
            stories.append({"title": page.heading if strong else "", "pages": [page]})
        else:
            stories[-1]["pages"].append(page)

    scored = []
    for story in stories:
        text = " ".join(p.text for p in story["pages"])
        score = len(text) + (400 if story["title"] else 0) + (300 if any(p.photo_path for p in story["pages"]) else 0)
        if story.get("photo"):
            score = 500
        if len(text) < 150 and not story.get("photo") and not story["title"]:
            continue
        scored.append((score, story))

    if not scored:  # nothing readable at all (scanned PDF, no OCR, no AI): one idea per few pages
        chunk = max(1, len(pages) // (count or 5))
        for start in range(0, len(pages), chunk):
            group = pages[start : start + chunk]
            scored.append((1, {"title": "", "pages": group}))

    wanted = count or max(1, min(7, len(scored)))
    chosen = sorted(scored, key=lambda item: -item[0])[:wanted]
    chosen.sort(key=lambda item: item[1]["pages"][0].page_no)

    ideas: list[IdeaDraft] = []
    all_text = " ".join(p.text for p in pages)
    for _, story in chosen:
        group: list[SourcePage] = story["pages"]
        text = " ".join(p.text for p in group)
        sentences = _sentences(text)
        numbers = [s for s in sentences if re.search(r"\d", s)]
        first_page = group[0].page_no
        heading = re.sub(r"^[^A-Za-zÄÖÜäöü0-9]+", "", story["title"] or "").strip()
        title = heading or (sentences[0][:70] if sentences else f"Highlight from page {first_page}")
        sentences = [s for s in sentences if not s.lower().startswith(title.lower()[:30])] or sentences
        if story.get("photo"):
            title = re.sub(r"[-_]+", " ", group[0].label.rsplit(".", 1)[0]).strip().capitalize() or "Photo highlight"
        image_page = next((p.page_no for p in group if p.photo_path), first_page)
        ideas.append(
            IdeaDraft(
                title=trim(title, 120),
                angle=" ".join(sentences[:2]) if sentences else "Visual highlight.",
                why=f"{len(group)} page(s) of content" + (", contains numbers" if numbers else ""),
                pages=[p.page_no for p in group],
                image_page=image_page,
                facts=(numbers[:5] + [s for s in sentences if s not in numbers])[:10],
                story=_join_limit(sentences, 2400),
            )
        )
    language = detect_language(all_text, minimum_words=20)
    if language not in {"", "en"}:
        # Hard rule: everything that reaches a post is English. Raises TranslationError if impossible.
        ideas = [english_idea(idea, language) for idea in ideas]
    else:
        ideas = [english_idea(idea, "en") for idea in ideas]
    return IdeasResult(ideas, language, True, "offline")


# ----------------------------------------------------------------------------- posts


POST_SCHEMA_ITEM = """{
    "headline": "max 60 chars, printed big on the image",
    "subline": "max 110 chars, printed small under the headline (may be empty)",
    "caption": "the post text WITHOUT hashtags",
    "hashtags": ["#Tag1", "#Tag2"]%s
  }"""
EXTRA_SHAPE = {
    "tiktok": ',\n    "slides": ["hook", "fact", "fact", "fact", "payoff", "call to action"]',
    "x": ',\n    "thread": ["second post", "third post", "last post with call to action"]',
}


def write_posts(
    idea: IdeaDraft,
    pages: list[SourcePage],
    channels: list[str],
    brand_name: str,
    voice: str,
    issue: str,
    feedback: str = "",
    previous: dict[str, PostDraft] | None = None,
    source_language: str = "",
) -> dict[str, PostDraft]:
    # `issue` and `source_language` are kept for compatibility. Posts no longer mention the issue,
    # so there is nothing to translate or cite.
    if ai.provider() is not None:
        return _ai_posts(idea, pages, channels, brand_name, voice, feedback, previous or {})
    return {channel: _offline_post(idea, channel, brand_name) for channel in channels}


def _ai_posts(idea, pages, channels, brand_name, voice, feedback, previous) -> dict[str, PostDraft]:
    focus = set(idea.pages) | ({idea.image_page} if idea.image_page else set())
    images, text = _pages_payload(pages, focus=focus, max_images=8)
    shape = "{\n" + ",\n".join(
        f'  "{c}": ' + POST_SCHEMA_ITEM % EXTRA_SHAPE.get(c, "") for c in channels
    ) + "\n}"
    rules = "\n".join(f"- {c}: {CHANNEL_RULES[c]}" for c in channels)
    prior = ""
    if previous:
        prior = "\nPrevious version (improve on it, keep what works):\n" + "\n".join(
            f"- {c}: headline={p.headline!r}; caption={p.caption[:400]!r}" for c, p in previous.items()
        )
    if feedback:
        prior += f"\nClient feedback to apply: {feedback}"
    system = (
        "You are a senior social media copywriter. Write in English only (translate faithfully from the source). "
        "Never invent facts, numbers, names or quotes that are not in the source. Each platform gets its own native copy, "
        "not the same text cut to length. " + STANDALONE_RULES
    )
    prompt = (
        f"{_brand_context(brand_name, voice)}\n\n"
        f"POST IDEA: {idea.title}\nANGLE: {idea.angle}\n"
        f"COMPLETE STORY (already in English, use all of it):\n{idea.story or '(see source text)'}\n"
        f"FACTS: {'; '.join(idea.facts)}\n\n"
        f"Platform rules:\n{rules}\n{prior}\n\n"
        f"Return JSON exactly in this shape:\n{shape}\n\nSOURCE TEXT (for checking facts):\n{text or '(see page images)'}"
    )
    result = ai.complete_json(system, prompt, images)
    out: dict[str, PostDraft] = {}
    for channel in channels:
        item = result.get(channel)
        if not isinstance(item, dict):
            out[channel] = _offline_post(idea, channel, brand_name)
            continue
        out[channel] = _normalise(
            channel,
            english_post(PostDraft(
                headline=str(item.get("headline", idea.title)),
                subline=str(item.get("subline", "")),
                caption=str(item.get("caption", "")),
                hashtags=[str(h) for h in item.get("hashtags", []) if str(h).strip()],
                slides=[str(s) for s in item.get("slides", []) if str(s).strip()],
                thread=[str(s) for s in item.get("thread", []) if str(s).strip()],
            )),
        )
    return out


THREAD_NUMBER = re.compile(r"^\s*\(?\d{1,2}\s*/\s*\d{1,2}\)?[\s:.\-]*")


def _normalise(channel: str, post: PostDraft) -> PostDraft:
    tags = []
    for tag in post.hashtags:
        tag = "#" + re.sub(r"[^\w]", "", tag.lstrip("#"))
        if len(tag) > 1 and tag.lower() not in {t.lower() for t in tags}:
            tags.append(tag)
    post.hashtags = tags[:8]
    post.headline = trim(strip_references(post.headline.strip()) or post.headline.strip(), 70)
    post.subline = trim(strip_references(post.subline.strip()), 130)
    post.caption = strip_references(post.caption.strip()) or post.subline or post.headline

    if channel == "x":
        budget = 280 - (len(" ".join(post.hashtags)) + 2 if post.hashtags else 0)
        post.caption = _trim_sentence(post.caption, max(budget, 120))
        if len(post.caption) + len(" ".join(post.hashtags)) + 2 > 280:
            post.hashtags = post.hashtags[:1]
        posts = []
        for raw in post.thread:
            text = strip_references(THREAD_NUMBER.sub("", raw.strip()))
            if text:
                posts.append(text)
        posts = posts[:MAX_THREAD]
        total = len(posts) + 1
        post.thread = []
        for index, text in enumerate(posts, start=2):
            prefix = f"{index}/{total} "
            post.thread.append(prefix + _trim_sentence(text, 275 - len(prefix)))
    else:
        post.thread = []
        post.caption = _trim_sentence(post.caption, SOFT_LIMITS[channel])

    slides = [strip_references(s) for s in post.slides if not _is_reference(s)]
    post.slides = [_short_line(s, 85) for s in slides if s.strip()][:10]
    if channel == "tiktok" and not post.slides:
        post.slides = [post.headline] + [trim(s, 85) for s in SENTENCE_SPLIT.split(post.caption)[:4] if s.strip()]
    return post


def _offline_post(idea: IdeaDraft, channel: str, brand_name: str) -> PostDraft:
    """Rule-based fallback: uses the whole story text, not a two-line teaser."""
    facts = idea.facts or ([idea.angle] if idea.angle else [])
    sentences = _sentences(idea.story) if idea.story else []
    sentences = sentences or facts
    tags = [t for t in (hashtag(brand_name),) if t]
    tags += [hashtag(w) for w in re.findall(r"[A-Za-zÄÖÜäöüß]{6,}", idea.title)[:2]]
    lead = idea.angle or idea.title
    if lead.lower().startswith(idea.title.lower()) and len(lead) > len(idea.title) + 20:
        lead = lead[len(idea.title):].lstrip(" ?!.:-–")  # don't repeat the headline in the subline
    subline = trim(lead, 110)
    limit = SOFT_LIMITS[channel]

    if channel == "x":
        hook = idea.title
        if sentences and len(hook) + 2 + len(sentences[0]) <= 250:
            hook = f"{idea.title}\n\n{sentences[0]}"
            rest = sentences[1:]
        else:
            rest = sentences
        thread: list[str] = []
        current = ""
        for sentence in rest:
            if current and len(current) + 1 + len(sentence) > 255:
                thread.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            thread.append(current)
        thread = thread[: MAX_THREAD - 1]
        if thread:
            thread[-1] = f"{thread[-1]} {NATIVE_CTA['x']}" if len(thread[-1]) + len(NATIVE_CTA["x"]) < 255 else thread[-1]
        post = PostDraft(idea.title, subline, hook, tags[:2], thread=thread)
    elif channel == "linkedin":
        cta = NATIVE_CTA["linkedin"]
        if sentences:
            paragraphs = _pack(_paragraphs(sentences, 3), limit - len(idea.title) - len(cta) - 12)
        else:
            paragraphs = []
        if not paragraphs and facts:
            paragraphs = ["\n".join(f"• {f}" for f in facts[:8])]
        caption = "\n\n".join([idea.title, *paragraphs, cta])
        post = PostDraft(idea.title, subline, caption, tags[:3])
    elif channel == "tiktok":
        slides = [idea.title] + [_short_line(f) for f in facts[:6]] + [NATIVE_CTA["tiktok"]]
        body = _join_limit(sentences, 700)
        post = PostDraft(idea.title, subline, f"{idea.title.rstrip('.!?')}. {body}".strip(), tags[:5], slides)
    else:  # instagram
        cta = NATIVE_CTA["instagram"]
        paragraphs = _pack(_paragraphs(sentences, 2), limit - len(idea.title) - len(cta) - 12)
        caption = "\n\n".join([idea.title, *paragraphs, cta])
        post = PostDraft(idea.title, subline, caption, tags[:8])
    return _normalise(channel, post)