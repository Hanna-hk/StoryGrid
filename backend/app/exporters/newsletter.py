import html
import re
from pathlib import Path

from app.copywrite import newsletter_paragraphs, trim
from app.exporters.context import RenderContext, contrast_text

STYLE = """
body{margin:0;padding:0;-webkit-text-size-adjust:100%}
img{border:0;display:block;max-width:100%;height:auto}
@media only screen and (max-width:620px){
  .container{width:100%!important}
  .pad{padding:24px 20px!important}
  .headline{font-size:28px!important;line-height:32px!important}
}
"""


def _e(text: str) -> str:
    return html.escape(text, quote=True)


def _stack(name: str, fallback: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9 \-]", "", name).strip()
    return f"'{clean}', {fallback}" if clean else fallback


def _paragraph(text: str, template_id: str) -> str:
    safe = _e(text)
    if template_id == "interview":
        match = re.match(r"^(Q|A)\s*[:.]\s*(.*)$", text, flags=re.S)
        if match:
            safe = f"<strong>{match.group(1)}:</strong> {_e(match.group(2))}"
    return safe


def render_newsletter(path: Path, ctx: RenderContext, base_url: str = "") -> dict:
    story = ctx.story
    heading = _stack(ctx.heading_font, "Georgia, 'Times New Roman', serif")
    body = _stack(ctx.body_font, "Arial, Helvetica, sans-serif")
    on_primary = contrast_text(ctx.primary)
    on_secondary = contrast_text(ctx.secondary)
    paragraphs = newsletter_paragraphs(story)
    truncated = len(paragraphs) < len(story.paragraphs)
    preheader = trim(story.deck or (paragraphs[0] if paragraphs else story.headline), 110)
    prefix = base_url.rstrip("/")

    if ctx.logo_url:
        brand_cell = f'<img src="{_e(prefix + ctx.logo_url)}" alt="{_e(story.brand_name)}" height="36" style="height:36px;width:auto">'
    else:
        brand_cell = f'<span style="font-family:{heading};font-size:20px;color:{on_primary}">{_e(story.brand_name)}</span>'

    parts: list[str] = []
    if ctx.images:
        hero = ctx.images[0]
        parts.append(
            f'<tr><td><img src="{_e(prefix + hero.url)}" alt="{_e(story.captions[0]) if story.captions else _e(story.headline)}" width="600" style="width:100%"></td></tr>'
        )
        if story.captions:
            parts.append(
                f'<tr><td style="padding:8px 32px 0;font-family:{body};font-size:12px;line-height:16px;color:#6B7280">{_e(story.captions[0])}</td></tr>'
            )

    content: list[str] = []
    if story.section:
        content.append(
            f'<p style="margin:0 0 8px;font-family:{body};font-size:13px;font-weight:bold;color:{ctx.accent}">{_e(story.section)}</p>'
        )
    content.append(
        f'<h1 class="headline" style="margin:0 0 12px;font-family:{heading};font-size:34px;line-height:38px;color:{ctx.primary}">{_e(story.headline)}</h1>'
    )
    if story.deck:
        content.append(f'<p style="margin:0 0 12px;font-family:{body};font-size:18px;line-height:26px;color:#3A3F4A">{_e(story.deck)}</p>')
    if story.byline:
        content.append(f'<p style="margin:0 0 20px;font-family:{body};font-size:13px;color:#6B7280">{_e(story.byline)}</p>')
    if story.pullquote and story.template_id in {"cover-story", "interview"}:
        content.append(
            f'<blockquote style="margin:0 0 24px;padding:4px 0 4px 18px;border-left:4px solid {ctx.accent};font-family:{heading};font-size:22px;line-height:30px;color:{ctx.primary}">{_e(story.pullquote)}</blockquote>'
        )
    for paragraph in paragraphs:
        content.append(
            f'<p style="margin:0 0 16px;font-family:{body};font-size:16px;line-height:26px;color:#1F2430">{_paragraph(paragraph, story.template_id)}</p>'
        )
    if truncated:
        content.append(
            f'<p style="margin:8px 0 0;font-family:{body};font-size:14px;line-height:22px;font-style:italic;color:#6B7280">The rest of this story stays in the print edition.</p>'
        )
    parts.append(f'<tr><td class="pad" style="padding:32px">{"".join(content)}</td></tr>')

    document = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(story.headline)}</title>
<style>{STYLE}</style>
</head>
<body style="background:#EDEFF2">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{_e(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#EDEFF2">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" class="container" width="600" cellpadding="0" cellspacing="0" style="width:600px;max-width:100%;background:#FFFFFF">
<tr><td style="padding:20px 32px;background:{ctx.primary}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td align="left">{brand_cell}</td>
<td align="right" style="font-family:{body};font-size:13px;color:{on_primary}">{_e(story.issue_label)}</td>
</tr></table>
</td></tr>
<tr><td style="height:4px;line-height:4px;font-size:4px;background:{ctx.accent}">&nbsp;</td></tr>
{"".join(parts)}
<tr><td style="padding:20px 32px;background:{ctx.secondary};font-family:{body};font-size:12px;line-height:18px;color:{on_secondary}">{_e(story.brand_name)}, {_e(story.issue_label)}</td></tr>
</table>
</td></tr>
</table>
</body>
</html>
"""
    path.write_text(document, encoding="utf-8")
    return {
        "subject": trim(story.headline, 78),
        "preheader": preheader,
        "width_px": 600,
        "paragraphs_included": len(paragraphs),
        "paragraphs_total": len(story.paragraphs),
        "truncated": truncated,
        "has_hero_image": bool(ctx.images),
    }
