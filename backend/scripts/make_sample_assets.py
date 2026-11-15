"""Write two test images into backend/samples: a CMYK TIFF and an RGB JPEG."""
from pathlib import Path

from PIL import Image, ImageDraw

out = Path(__file__).resolve().parent.parent / "samples"
out.mkdir(exist_ok=True)


def gradient(size, start, end, mode):
    width, height = size
    image = Image.new(mode, size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / (height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(start, end)))
    return image


cmyk = gradient((2400, 1600), (200, 80, 0, 20), (30, 160, 120, 90), "CMYK")
ImageDraw.Draw(cmyk).ellipse((900, 500, 1500, 1100), fill=(0, 200, 220, 0))
cmyk.save(out / "cover_cmyk.tif", compression="tiff_lzw")

rgb = gradient((1600, 1000), (240, 190, 90), (40, 70, 120), "RGB")
ImageDraw.Draw(rgb).rectangle((200, 200, 700, 700), outline=(255, 255, 255), width=12)
rgb.save(out / "detail_rgb.jpg", quality=90)
print("Wrote", out / "cover_cmyk.tif", "and", out / "detail_rgb.jpg")
