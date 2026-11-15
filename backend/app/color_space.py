from pathlib import Path

from PIL import Image


class ColorError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def inspect_and_derivative(original: Path, web_path: Path) -> dict[str, int | str]:
    try:
        with Image.open(original) as image:
            image.load()
            mode = image.mode
            width, height = image.size
            if mode == "CMYK":
                space = "CMYK"
            elif mode in {"RGB", "RGBA", "P", "L", "LA"}:
                space = "sRGB"
            else:
                space = mode
            web = image.convert("RGB")
    except Exception as exc:
        raise ColorError(f"Could not read {original.name} as an image.") from exc
    web_path.parent.mkdir(parents=True, exist_ok=True)
    web.save(web_path, "JPEG", quality=88)
    return {"color_space": space, "width": width, "height": height}
