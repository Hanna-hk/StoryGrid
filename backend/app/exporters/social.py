from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.copywrite import lead_and_support
from app.exporters.context import RenderContext, contrast_text
from app.fonts import sans_font, serif_font

SPECS: dict[str, dict] = {
    "instagram": {"size": (1080, 1350), "limit": 300, "format": "4:5 portrait"},
    "linkedin": {"size": (1200, 627), "limit": 700, "format": "1.91:1 landscape"},
    "x": {"size": (1600, 900), "limit": 280, "format": "16:9 landscape"},
}


def _font(path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _fit(draw, text: str, font_path: str | None, start: int, minimum: int, max_width: int, max_height: int):
    size = start
    while True:
        font = _font(font_path, size)
        lines = _wrap(draw, text, font, max_width)
        line_height = int(size * 1.22)
        if len(lines) * line_height <= max_height or size <= minimum:
            break
        size -= 4
    allowed = max(1, max_height // line_height)
    if len(lines) > allowed:
        lines = lines[:allowed]
        lines[-1] = lines[-1].rstrip(" .,;:") + "..."
    return font, lines, line_height


def render_social(channel: str, path: Path, ctx: RenderContext, copy_text: str) -> dict:
    spec = SPECS[channel]
    width, height = spec["size"]
    story = ctx.story
    pad = int(width * 0.07)
    lead, support = lead_and_support(story)
    serif, sans = serif_font(), sans_font()

    if ctx.images:
        with Image.open(ctx.images[0].path) as source:
            canvas = ImageOps.fit(source.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
        canvas = Image.alpha_composite(canvas.convert("RGBA"), Image.new("RGBA", (width, height), (10, 12, 18, 150)))
        text_color = "#FFFFFF"
    else:
        canvas = Image.new("RGBA", (width, height), ctx.primary)
        text_color = contrast_text(ctx.primary)
    draw = ImageDraw.Draw(canvas)

    top = pad
    footer_h = int(height * 0.09)
    if ctx.logo_path and ctx.logo_path.exists():
        try:
            with Image.open(ctx.logo_path) as raw:
                logo = raw.convert("RGBA")
            logo.thumbnail((int(width * 0.22), int(height * 0.08)))
            canvas.paste(logo, (width - pad - logo.width, pad), logo)
        except Exception:
            pass
    if story.section:
        draw.text((pad, top), story.section, font=_font(sans, int(width * 0.026)), fill=ctx.accent)
        top += int(width * 0.05)

    bar_y = int(height * 0.30)
    draw.rectangle((pad, bar_y, pad + int(width * 0.12), bar_y + 10), fill=ctx.accent)
    text_top = bar_y + 36
    text_width = width - 2 * pad
    available = height - footer_h - pad - text_top

    support_budget = int(available * 0.28) if support and support != lead else 0
    lead_font, lead_lines, lead_lh = _fit(
        draw, lead, serif, int(width * 0.075), int(width * 0.034), text_width, available - support_budget
    )
    y = text_top
    for line in lead_lines:
        draw.text((pad, y), line, font=lead_font, fill=text_color)
        y += lead_lh
    if support_budget:
        y += int(height * 0.025)
        sup_font, sup_lines, sup_lh = _fit(
            draw, support, sans, int(width * 0.032), int(width * 0.022), text_width, height - footer_h - pad - y
        )
        for line in sup_lines:
            draw.text((pad, y), line, font=sup_font, fill=text_color)
            y += sup_lh

    footer_font = _font(sans, int(width * 0.024))
    footer_y = height - pad - int(width * 0.024)
    draw.text((pad, footer_y), story.brand_name, font=footer_font, fill=text_color)
    label_w = draw.textlength(story.issue_label, font=footer_font)
    draw.text((width - pad - label_w, footer_y), story.issue_label, font=footer_font, fill=text_color)

    canvas.convert("RGB").save(path, "PNG", optimize=True)
    return {
        "width": width,
        "height": height,
        "format": spec["format"],
        "character_limit": spec["limit"],
        "characters": len(copy_text),
        "within_limit": len(copy_text) <= spec["limit"],
        "lead": lead,
        "used_image": bool(ctx.images),
    }
