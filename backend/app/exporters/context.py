from dataclasses import dataclass
from pathlib import Path

from app.copywrite import Story


@dataclass
class ImageRef:
    path: Path
    url: str
    filename: str
    width: int
    height: int
    color_space: str


@dataclass
class RenderContext:
    story: Story
    primary: str
    secondary: str
    accent: str
    heading_font: str
    body_font: str
    logo_path: Path | None
    logo_url: str | None
    images: list[ImageRef]


def _linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast_text(background: str) -> str:
    """Black or white, whichever reads better on the given background."""
    return "#141414" if luminance(background) > 0.45 else "#FFFFFF"
