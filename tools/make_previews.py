"""Makes the sample report preview shown next to the price on security.html:
the top of page 2 of security/sample/report.pdf (the sample label, the headline
and the first findings), cropped and saved as WebP at 1x and 2x.

Run by hand after the PDF changes, then rebuild:
    python -m pip install -r requirements-tools.txt   # once, for pypdfium2
    python tools/make_previews.py
    python build.py

Headless Chrome only draws an empty viewer for a PDF, so pypdfium2 renders the
page. It is a tools-only dependency, kept out of requirements.txt and CI.
"""
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "security" / "sample"
PAGE = 2                  # 1-based page number
CROP_TOP_FRACTION = 0.31  # the label banner, the headline, "What was wrong" and "What it meant for you"
WIDTHS = {"report-page-2.webp": 360, "report-page-2@2x.webp": 720}


def main():
    pdf = pdfium.PdfDocument(str(SAMPLE / "report.pdf"))
    page = pdf[PAGE - 1]
    big = page.render(scale=3).to_pil().convert("RGB")  # render large, then shrink, for clean text
    top = big.crop((0, 0, big.width, round(big.height * CROP_TOP_FRACTION)))
    for name, w in WIDTHS.items():
        h = round(top.height * w / top.width)
        out = SAMPLE / name
        top.resize((w, h), Image.LANCZOS).save(out, "WEBP", quality=82, method=6)
        print(f"{out.relative_to(ROOT).as_posix()}: {w}x{h}, {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
