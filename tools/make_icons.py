"""Draws the PNG app icons from the same design as assets/favicon.svg: a navy
square, a white bold P and a blue dot. Run: python tools/make_icons.py

This is separate from build.py because font rasterising differs between
systems; the PNGs are committed, so CI never redraws them. It needs Pillow and
Arial Bold (the font the SVG mark names).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
NAVY, WHITE, BLUE = (20, 33, 61), (246, 247, 249), (61, 111, 224)
FONTS = ["C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/msttcorefonts/Arial_Bold.ttf",
         "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
SCALE = 4  # draw large, then downsample for smooth edges


def font_path():
    for f in FONTS:
        if Path(f).exists():
            return f
    sys.exit("Arial Bold not found. Install it or add its path to FONTS.")


def icon(size, rounded):
    s = size * SCALE
    u = s / 64  # one unit of the 64x64 SVG viewBox
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=round(6 * u), fill=NAVY)
    else:  # iOS rounds apple-touch-icon corners itself and wants no transparency
        d.rectangle([0, 0, s - 1, s - 1], fill=NAVY)
    f = ImageFont.truetype(font_path(), round(36 * u))
    # SVG: text-anchor middle at x=30, baseline at y=45
    d.text((30 * u, 45 * u), "P", font=f, fill=WHITE, anchor="ms")
    d.rectangle([44 * u, 46 * u, 52 * u - 1, 54 * u - 1], fill=BLUE)
    img = img.resize((size, size), Image.LANCZOS)
    if not rounded:
        img = img.convert("RGB")
    return img


def main():
    out = ROOT / "assets"
    for name, size, rounded in [("apple-touch-icon.png", 180, False), ("icon-192.png", 192, True), ("icon-512.png", 512, True)]:
        icon(size, rounded).save(out / name, optimize=True)  # no metadata chunks, so reruns give the same bytes
        print("wrote assets/" + name)


if __name__ == "__main__":
    main()
