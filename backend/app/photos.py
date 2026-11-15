"""Find the real photos inside a scanned magazine page and cut them out.

Scanned PDFs are one big picture per page, so "use the article's photos" means locating the
photo areas on that picture. Heuristic: a photo is a large area with almost no plain paper
(white) and lots of tonal variation; text columns are mostly paper, coloured boxes are flat.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

GRID_W = 320  # analysis width in px
CELL = 8  # px per analysis cell
MIN_AREA = 0.02  # of the page
MIN_SIDE = 0.1  # of page width/height


def _components(mask: np.ndarray) -> list[list[tuple[int, int]]]:
    seen = np.zeros_like(mask, dtype=bool)
    rows, cols = mask.shape
    out = []
    for r in range(rows):
        for c in range(cols):
            if not mask[r, c] or seen[r, c]:
                continue
            stack, comp = [(r, c)], []
            seen[r, c] = True
            while stack:
                y, x = stack.pop()
                comp.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < rows and 0 <= nx < cols and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            out.append(comp)
    return out


def _dilate(mask: np.ndarray) -> np.ndarray:
    out = mask.copy()
    out[1:, :] |= mask[:-1, :]
    out[:-1, :] |= mask[1:, :]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def _erode(mask: np.ndarray) -> np.ndarray:
    out = mask.copy()
    out[1:, :] &= mask[:-1, :]
    out[:-1, :] &= mask[1:, :]
    out[:, 1:] &= mask[:, :-1]
    out[:, :-1] &= mask[:, 1:]
    return out


def _flat_panel(region: np.ndarray) -> bool:
    """A coloured info box (one colour + text) rather than a photo."""
    pixels = region.reshape(-1, 3)
    if len(pixels) == 0:
        return True
    dominant = np.median(pixels, axis=0)
    close = (np.abs(pixels - dominant).sum(axis=1) < 45).mean()
    return close > 0.55


def _runs(values: np.ndarray, threshold: float) -> list[tuple[int, int]]:
    """Index ranges where values >= threshold."""
    runs, start = [], None
    for index, value in enumerate(values):
        if value >= threshold and start is None:
            start = index
        elif value < threshold and start is not None:
            runs.append((start, index))
            start = None
    if start is not None:
        runs.append((start, len(values)))
    return runs


def _refine(raw: np.ndarray, y0: int, y1: int, x0: int, x1: int) -> list[tuple[int, int, int, int]]:
    """Split side-by-side photos at their white gutter and trim caption/text edges."""
    out = []
    for cx0, cx1 in _runs(raw[y0:y1, x0:x1].mean(axis=0), 0.35):
        for cy0, cy1 in _runs(raw[y0:y1, x0 + cx0 : x0 + cx1].mean(axis=1), 0.5):
            out.append((y0 + cy0, y0 + cy1, x0 + cx0, x0 + cx1))
    return out


def find_photo_boxes(path: Path, max_photos: int = 4) -> list[tuple[float, float, float, float]]:
    """Boxes (x0, y0, x1, y1) as fractions of the page, biggest first."""
    with Image.open(path) as raw:
        image = raw.convert("RGB")
    scale = GRID_W / image.width
    small = image.resize((GRID_W, max(CELL, int(image.height * scale))), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    lum = arr.mean(axis=2)
    rows, cols = lum.shape[0] // CELL, lum.shape[1] // CELL
    # paper colour of this scan (scans are rarely pure white): bright end of the histogram
    paper = float(np.percentile(lum, 97))
    ink = (lum[: rows * CELL, : cols * CELL] < paper - 25).reshape(rows, CELL, cols, CELL).mean(axis=(1, 3))
    # photos are mostly "not paper"; text columns are mostly paper with thin dark strokes
    mask = ink > 0.5
    mask = _erode(_erode(_dilate(_dilate(mask))))
    boxes = []
    raw = ink > 0.5
    candidates = []
    for comp in _components(mask):
        ys = [p[0] for p in comp]
        xs = [p[1] for p in comp]
        candidates += _refine(raw, min(ys), max(ys) + 1, min(xs), max(xs) + 1)
    for y0, y1, x0, x1 in candidates:
        h, w = (y1 - y0) / rows, (x1 - x0) / cols
        fill = raw[y0:y1, x0:x1].mean()
        if h * w < MIN_AREA or h < MIN_SIDE or w < MIN_SIDE or fill < 0.6:
            continue
        region = arr[y0 * CELL : y1 * CELL, x0 * CELL : x1 * CELL]
        if _flat_panel(region) or region.mean(axis=2).std() < 25:
            continue
        boxes.append((x0 / cols, y0 / rows, x1 / cols, y1 / rows, h * w))
    boxes.sort(key=lambda b: -b[4])
    return [b[:4] for b in boxes[:max_photos]]


def crop_photos(path: Path, out_dir: Path, stem: str, min_px: int = 380) -> list[Path]:
    saved = []
    with Image.open(path) as raw:
        image = raw.convert("RGB")
    for index, (x0, y0, x1, y1) in enumerate(find_photo_boxes(path)):
        pad = 0.004
        box = (
            int(max(0, x0 + pad) * image.width), int(max(0, y0 + pad) * image.height),
            int(min(1, x1 - pad) * image.width), int(min(1, y1 - pad) * image.height),
        )
        crop = image.crop(box)
        if min(crop.size) < min_px:
            continue
        target = out_dir / f"{stem}-photo{index + 1}.jpg"
        crop.save(target, "JPEG", quality=90)
        saved.append(target)
    return saved
