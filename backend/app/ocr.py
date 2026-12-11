"""Optional offline OCR for scanned magazines (used only when no AI key is set).

Tries, in order:
  1. Tesseract (pytesseract + the tesseract program with German+English data) - best for German.
  2. RapidOCR (pip install rapidocr_onnxruntime) - no extra program needed, works on Windows.
If neither is installed, scanned pages simply have no text and the UI says so.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass
class OcrLine:
    text: str
    height: float  # px, used to find headlines
    y: float
    x: float = 0.0


@lru_cache(maxsize=1)
def engine() -> str | None:
    try:
        import pytesseract  # noqa: F401

        if shutil.which("tesseract"):
            return "tesseract"
    except ImportError:
        pass
    try:
        import rapidocr_onnxruntime  # noqa: F401

        return "rapidocr"
    except ImportError:
        return None


@lru_cache(maxsize=1)
def _rapid():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def reading_order(lines: list[OcrLine]) -> list[OcrLine]:
    """Magazine pages have columns: read each column top to bottom, columns left to right.

    Lines whose left edges are close together belong to the same column; very wide lines
    (headlines spanning columns) are read first in their vertical position.
    """
    if not lines:
        return lines
    width = max(line.x + 1 for line in lines) or 1
    tolerance = width * 0.06
    starts: list[float] = []
    for x in sorted(line.x for line in lines):
        if not starts or x - starts[-1] > tolerance:
            starts.append(x)
    def column(line: OcrLine) -> int:
        return max(i for i, start in enumerate(starts) if line.x >= start - 1)
    return sorted(lines, key=lambda line: (column(line), line.y))


def read_lines(path: Path) -> list[OcrLine]:
    kind = engine()
    if kind == "tesseract":
        import pytesseract
        from PIL import Image

        langs = pytesseract.get_languages(config="")
        lang = "+".join(code for code in ("deu", "eng") if code in langs) or "eng"
        with Image.open(path) as image:
            data = pytesseract.image_to_data(image, lang=lang, output_type=pytesseract.Output.DICT)
        lines: dict[tuple, list[int]] = {}
        for index, word in enumerate(data["text"]):
            if word.strip() and float(data["conf"][index]) > 40:
                key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
                lines.setdefault(key, []).append(index)
        out = []
        # Tesseract numbers blocks in reading order (column by column): keep that order.
        for key in sorted(lines):
            indexes = lines[key]
            text = " ".join(data["text"][i] for i in indexes)
            height = max(data["height"][i] for i in indexes)
            out.append(OcrLine(text, float(height), float(min(data["top"][i] for i in indexes)), float(min(data["left"][i] for i in indexes))))
        return out
    if kind == "rapidocr":
        result, _ = _rapid()(str(path))
        out = []
        for box, text, score in result or []:
            if float(score) < 0.6:
                continue
            ys = [point[1] for point in box]
            xs = [point[0] for point in box]
            out.append(OcrLine(text, max(ys) - min(ys), min(ys), min(xs)))
        return reading_order(out)
    return []
