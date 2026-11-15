from pathlib import Path

SERIF_CANDIDATES = [
    Path(r"C:\Windows\Fonts\georgia.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
    Path("/System/Library/Fonts/Supplemental/Georgia.ttf"),
]
SANS_CANDIDATES = [
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
]


def _first(paths: list[Path]) -> str | None:
    for path in paths:
        if path.exists():
            return str(path)
    return None


def serif_font() -> str | None:
    return _first(SERIF_CANDIDATES)


def sans_font() -> str | None:
    return _first(SANS_CANDIDATES)
