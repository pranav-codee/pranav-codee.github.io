"""Makes the Archivo files the site actually serves, from the upstream files in
tools/fonts-src/. Run: python tools/optimise_fonts.py

1. archivo-latin-400-700.woff2 and archivo-latin-ext-400-700.woff2: the variable
   fonts with their axes cut to the ranges the site uses (weight 400 to 700,
   width 100% to 110%). The main file drops from 90 KB to about 52 KB.
2. archivo-rupee.woff2: the rupee sign (U+20B9) alone, about 1.7 KB, so a page
   showing a price doesn't download the whole latin-ext file for one glyph.

site.css declares the same ranges in @font-face. If a page ever needs a weight
or width outside them, widen AXES here and in site.css together, then rerun.

The upstream files (archivo-latin.woff2, archivo-latin-ext.woff2) are kept
unchanged in tools/fonts-src/, outside assets/, since the site never loads them. Archivo is under the SIL Open Font License 1.1 with
no Reserved Font Name, so the derived files may keep the name. Needs fontTools
and brotli (pip install fonttools brotli). Like the icons, the output is
committed and CI never regenerates it.
"""
import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

SRC = Path(__file__).resolve().parent / "fonts-src"
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
AXES = {"wght": (400, 700), "wdth": (100, 110)}


def limited(name):
    # recalcTimestamp=False keeps the head table's dates, so reruns give identical bytes.
    font = instancer.instantiateVariableFont(TTFont(SRC / f"{name}.woff2", recalcTimestamp=False), AXES)
    font.flavor = "woff2"
    return font


def save(font, name):
    out = FONTS / name
    font.save(out)
    print(f"wrote assets/fonts/{name} ({out.stat().st_size:,} bytes)")


def main():
    save(limited("archivo-latin"), "archivo-latin-400-700.woff2")
    ext = limited("archivo-latin-ext")
    save(ext, "archivo-latin-ext-400-700.woff2")

    buf = io.BytesIO()
    ext.save(buf)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]  # keep the copyright and licence entries
    rupee = TTFont(io.BytesIO(buf.getvalue()), recalcTimestamp=False)
    s = subset.Subsetter(opts)
    s.populate(unicodes=[0x20B9])
    s.subset(rupee)
    out = FONTS / "archivo-rupee.woff2"
    subset.save_font(rupee, str(out), opts)
    print(f"wrote assets/fonts/archivo-rupee.woff2 ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
