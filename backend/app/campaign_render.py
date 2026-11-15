"""Step 3 (visuals): platform-sized images, a TikTok video, and the trademark stamp on everything."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from app.exporters.context import contrast_text
from app.fonts import sans_font, serif_font

# Recommended upload sizes per platform (pixels).
SPECS: dict[str, dict] = {
    "instagram": {"size": (1080, 1350), "format": "4:5 portrait feed post"},
    "linkedin": {"size": (1200, 1200), "format": "1:1 square feed image"},
    "x": {"size": (1600, 900), "format": "16:9 landscape"},
    "tiktok": {"size": (1080, 1920), "format": "9:16 vertical video"},
}
VIDEO_FPS = 24
SECONDS_PER_SLIDE = 2.6


class Look:
    """Brand look passed in by the caller."""

    def __init__(self, primary: str, accent: str, brand_name: str, trademark: str, logo_path: Path | None):
        self.primary = primary
        self.accent = accent
        self.brand_name = brand_name
        self.trademark = trademark.strip() or f"{brand_name}™"
        self.logo_path = logo_path if logo_path and logo_path.exists() else None


def _font(path: str | None, size: int):
    if path:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _wrap(draw, text: str, font, max_width: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _fit(draw, text, font_path, start, minimum, max_width, max_height):
    size = start
    while True:
        font = _font(font_path, size)
        lines = _wrap(draw, text, font, max_width)
        line_h = int(size * 1.18)
        if len(lines) * line_h <= max_height or size <= minimum:
            break
        size -= 3
    allowed = max(1, max_height // line_h)
    if len(lines) > allowed:
        lines = lines[:allowed]
        lines[-1] = lines[-1].rstrip(" .,;:") + "…"
    return font, lines, line_h


def _gradient(width: int, height: int, start_frac: float, strength: int = 215) -> Image.Image:
    """Transparent at the top, dark at the bottom, so white text is always readable."""
    column = Image.new("L", (1, height))
    start = int(height * start_frac)
    for y in range(height):
        value = 0 if y < start else int(strength * ((y - start) / max(1, height - start)) ** 0.85)
        column.putpixel((0, y), value)
    alpha = column.resize((width, height))
    layer = Image.new("RGBA", (width, height), (8, 10, 16, 0))
    layer.putalpha(alpha)
    return layer


def _crop_box(image: Image.Image, box: list[float] | None) -> Image.Image:
    if not box:
        return image
    w, h = image.size
    x0, y0, x1, y1 = box
    return image.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))


def background(size: tuple[int, int], source: Path | None, mode: str, look: Look, box: list[float] | None = None) -> Image.Image:
    """`photo`: full-bleed photo. `page`: the magazine page shown as a printed page on brand colour."""
    width, height = size
    if source is None or not source.exists():
        return Image.new("RGBA", size, look.primary)
    with Image.open(source) as raw:
        image = raw.convert("RGB")
    if mode == "split":
        # landscape post, portrait photo: photo panel on the right, text on brand colour on the left
        canvas = Image.new("RGBA", size, look.primary)
        panel = ImageOps.fit(image, (int(width * 0.48), height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
        canvas.paste(panel, (width - panel.width, 0))
        return canvas
    if mode == "photo":
        image = _crop_box(image, box)
        return ImageOps.fit(image, size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.4)).convert("RGBA")
    # page mode: blurred page as backdrop + the page itself with a drop shadow
    canvas = ImageOps.fit(image, size, method=Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(28))
    canvas = Image.blend(canvas, Image.new("RGB", size, look.primary), 0.72).convert("RGBA")
    portrait = height >= width
    max_w = int(width * (0.74 if portrait else 0.42))
    max_h = int(height * (0.52 if portrait else 0.78))
    page = image.copy()
    page.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    x = (width - page.width) // 2 if portrait else int(width * 0.53)
    y = int(height * (0.11 if portrait else 0.11))
    shadow = Image.new("RGBA", (page.width + 60, page.height + 60), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle((30, 30, 30 + page.width, 30 + page.height), fill=(0, 0, 0, 120))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)), (x - 22, y - 14))
    canvas.paste(page, (x, y))
    return canvas


def stamp_trademark(canvas: Image.Image, look: Look, color: str = "#FFFFFF") -> None:
    """Logo (if uploaded) + trademark line, bottom-right, on every post and every video frame."""
    width, height = canvas.size
    pad = int(min(width, height) * 0.045)
    font = _font(sans_font(), max(18, int(min(width, height) * 0.026)))
    draw = ImageDraw.Draw(canvas)
    text_w = draw.textlength(look.trademark, font=font)
    x = width - pad - text_w
    y = height - pad - font.size
    if look.logo_path:
        try:
            with Image.open(look.logo_path) as raw:
                logo = raw.convert("RGBA")
            logo.thumbnail((int(width * 0.16), int(font.size * 1.9)))
            canvas.alpha_composite(logo, (int(x - logo.width - pad * 0.4), int(y + font.size / 2 - logo.height / 2)))
        except Exception:
            pass
    draw.text((x + 2, y + 2), look.trademark, font=font, fill=(0, 0, 0, 110))
    draw.text((x, y), look.trademark, font=font, fill=color)


def _text_block(canvas: Image.Image, look: Look, headline: str, subline: str, mode: str) -> None:
    width, height = canvas.size
    draw = ImageDraw.Draw(canvas)
    pad = int(width * 0.07)
    portrait = height >= width
    serif, sans = serif_font(), sans_font()
    if mode == "split":
        left, right, top, bottom = pad, int(width * 0.48), int(height * 0.2), int(height * 0.84)
    elif mode == "page" and not portrait:
        left, right, top, bottom = pad, int(width * 0.49), int(height * 0.16), int(height * 0.84)
    elif mode == "page":
        left, right, top, bottom = pad, width - pad, int(height * 0.66), height - int(height * 0.1)
    else:
        left, right, top, bottom = pad, width - pad, int(height * (0.55 if portrait else 0.42)), height - int(height * 0.11)
    text_w = right - left
    avail = bottom - top
    sub_budget = int(avail * 0.3) if subline else 0
    draw.rectangle((left, top - 26, left + int(width * 0.1), top - 16), fill=look.accent)
    font, lines, lh = _fit(draw, headline, serif, int(width * (0.075 if portrait else 0.05)), int(width * 0.032), text_w, avail - sub_budget)
    y = top
    color = "#FFFFFF" if mode == "photo" else contrast_text(look.primary)
    for line in lines:
        draw.text((left, y), line, font=font, fill=color)
        y += lh
    if subline:
        y += int(height * 0.015)
        sfont, slines, slh = _fit(draw, subline, sans, int(width * (0.034 if portrait else 0.024)), int(width * 0.02), text_w, bottom - y)
        for line in slines:
            draw.text((left, y), line, font=sfont, fill=color)
            y += slh


def layout_for(size: tuple[int, int], source: Path | None, mode: str) -> str:
    """Portrait photos on landscape posts would lose heads and feet when cropped: use a split layout."""
    if mode != "photo" or source is None or not source.exists() or size[0] <= size[1]:
        return mode
    with Image.open(source) as raw:
        aspect = raw.width / raw.height
    return "split" if aspect < 1.15 else mode


def render_image(channel: str, path: Path, source: Path | None, mode: str, box, look: Look, headline: str, subline: str) -> dict:
    size = SPECS[channel]["size"]
    mode = layout_for(size, source, mode)
    canvas = background(size, source, mode, look, box)
    if mode == "photo":
        canvas.alpha_composite(_gradient(*size, 0.32))
    _text_block(canvas, look, headline, subline, mode)
    stamp_trademark(canvas, look, "#FFFFFF" if mode == "photo" else contrast_text(look.primary))
    canvas.convert("RGB").save(path, "JPEG", quality=90)
    return {"width": size[0], "height": size[1], "format": SPECS[channel]["format"]}


def _clip_frames(clip: Path, width: int, height: int):
    """Frames of an existing MP4 (e.g. a Sora clip), cover-cropped to width x height, looped forever."""
    import imageio_ffmpeg

    while True:
        reader = imageio_ffmpeg.read_frames(str(clip))
        meta = reader.__next__()
        src_w, src_h = meta["size"]
        produced = False
        for raw in reader:
            frame = Image.frombytes("RGB", (src_w, src_h), raw)
            yield ImageOps.fit(frame, (width, height), method=Image.Resampling.BILINEAR)
            produced = True
        if not produced:
            return


def _mux_audio(video: Path, clip: Path) -> None:
    """Keep the AI clip's soundtrack, if it has one."""
    import subprocess

    import imageio_ffmpeg

    out = video.with_name(video.stem + "-a.mp4")
    result = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(video), "-i", str(clip),
         "-map", "0:v", "-map", "1:a?", "-c:v", "copy", "-c:a", "aac", "-shortest", str(out)],
        capture_output=True,
    )
    if result.returncode == 0 and out.exists() and out.stat().st_size > 0:
        out.replace(video)
    else:
        out.unlink(missing_ok=True)


def render_video(
    path: Path,
    scenes: list[tuple[Path | None, str]],
    look: Look,
    slides: list[str],
    clip: Path | None = None,
) -> dict:
    """9:16 MP4 for TikTok, trademark on every frame.

    * scenes: (image, mode) per scene - article photos and generated pictures; scene i shows slide i.
    * clip:   an AI-generated video (Sora). Its frames replace the still scenes; text slides are laid over it.
    Uses the ffmpeg binary bundled with the `imageio-ffmpeg` pip package.
    """
    import imageio_ffmpeg

    width, height = SPECS["tiktok"]["size"]
    slides = [s for s in slides if s.strip()][:5] or ["New issue out now"]
    scenes = scenes or [(None, "page")]
    per_slide = int(VIDEO_FPS * SECONDS_PER_SLIDE)
    fade = 6
    total = per_slide * len(slides)

    bases = []
    for index in range(len(slides)):
        source, mode = scenes[index % len(scenes)]
        mode = "photo" if mode == "split" else mode
        bases.append(background((int(width * 1.12), int(height * 1.12)), source, mode, look).convert("RGB"))
    shade = _gradient(width, height, 0.25, 230)

    overlays = []
    for text in slides:
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        pad = int(width * 0.08)
        font, lines, lh = _fit(draw, text, serif_font(), 96, 52, width - 2 * pad, int(height * 0.3))
        y = int(height * 0.6)
        draw.rectangle((pad, y - 30, pad + 120, y - 20), fill=look.accent)
        for line in lines:
            draw.text((pad + 3, y + 3), line, font=font, fill=(0, 0, 0, 140))
            draw.text((pad, y), line, font=font, fill="#FFFFFF")
            y += lh
        overlays.append(layer)
    mark = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    stamp_trademark(mark, look)
    clip_frames = _clip_frames(clip, width, height) if clip else None

    writer = imageio_ffmpeg.write_frames(
        str(path), (width, height), fps=VIDEO_FPS, codec="libx264", quality=7,
        pix_fmt_out="yuv420p", macro_block_size=8, ffmpeg_log_level="error",
    )
    writer.send(None)
    try:
        for frame_no in range(total):
            slide = min(frame_no // per_slide, len(slides) - 1)
            local = frame_no - slide * per_slide
            frame = None
            if clip_frames is not None:
                frame = next(clip_frames, None)
            if frame is None:
                base = bases[slide]
                t = local / max(per_slide - 1, 1)
                zoom = 1.0 + 0.08 * t
                cw = int(base.width / zoom)
                ch = int(cw * height / width)
                ox = int((base.width - cw) * (0.5 + (0.06 if slide % 2 else -0.06) * math.sin(t * math.pi)))
                oy = int((base.height - ch) * 0.4)
                frame = base.crop((ox, oy, ox + cw, oy + ch)).resize((width, height), Image.Resampling.BILINEAR)
            frame = frame.convert("RGBA")
            frame.alpha_composite(shade)
            alpha = min(1.0, (local + 1) / fade, (per_slide - local) / fade) if len(slides) > 1 else min(1.0, (local + 1) / fade)
            overlay = overlays[slide]
            if alpha < 1.0:
                overlay = overlay.copy()
                overlay.putalpha(overlay.getchannel("A").point(lambda v, a=alpha: int(v * a)))
            frame.alpha_composite(overlay)
            frame.alpha_composite(mark)
            ImageDraw.Draw(frame).rectangle((0, 0, int(width * (frame_no + 1) / total), 8), fill=look.accent)
            writer.send(frame.convert("RGB").tobytes())
    finally:
        writer.close()
    if clip:
        _mux_audio(path, clip)
    return {"width": width, "height": height, "format": SPECS["tiktok"]["format"], "seconds": round(total / VIDEO_FPS, 1), "fps": VIDEO_FPS}
