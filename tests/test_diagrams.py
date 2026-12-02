"""Checks the diagrams that diagrams.py draws, apart from the built pages (tests/check_site.py
covers those).

- Every diagram parses as XML and is labelled by a non-empty <title>.
- The wide and tall copies of a diagram share no ids, and nor do two instances with different
  prefixes.
- The email security page and "Why your invoices land in spam" draw the same checkpoints diagram,
  apart from its id prefixes.
- An unknown <!-- diagram: name --> stops the build.
- The preview image's size in build.py matches the files tools/make_previews.py wrote.
Run: python -m unittest discover -s tests -p "test_*.py"
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import diagrams  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"


def svgs(figure_html):
    """The <svg> elements of a figure, parsed as XML."""
    root = ET.fromstring(figure_html.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" '))
    return [e for e in root.iter() if e.tag == SVG + "svg"]


def webp_size(path):
    """Width and height from a WebP file's header, so the test needs no image library."""
    b = Path(path).read_bytes()
    assert b[:4] == b"RIFF" and b[8:12] == b"WEBP", path
    kind = b[12:16]
    if kind == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if kind == b"VP8 ":
        w, h = struct.unpack("<HH", b[26:30])
        return w & 0x3FFF, h & 0x3FFF
    if kind == b"VP8L":
        n = int.from_bytes(b[21:25], "little")
        return 1 + (n & 0x3FFF), 1 + ((n >> 14) & 0x3FFF)
    raise AssertionError(f"{path}: unknown WebP chunk {kind!r}")


def ids(html):
    return re.findall(r'\bid="([^"]+)"', html)


class DiagramTest(unittest.TestCase):
    def all_figures(self):
        out = {name: fn(f"t-{name}") for name, fn in diagrams.POST_DIAGRAMS.items()}
        out.update({f"thumb-{n}": diagrams.thumb(n, f"t-th-{n}") for n in ("epic", "toydb", "modugo")})
        days = [{"day": d, "share_pass": 50 + d} for d in range(1, 22)]
        out["mini-chart"] = diagrams.mini_chart("t-mc", days, 21, "A test chart.")
        return out

    def test_every_diagram_parses_and_has_a_title(self):
        for name, html in self.all_figures().items():
            with self.subTest(diagram=name):
                found = svgs(html if html.startswith("<figure") else f"<div>{html}</div>")
                self.assertTrue(found, "no <svg>")
                for s in found:
                    self.assertEqual(s.get("role"), "img")
                    first = s[0]
                    self.assertEqual(first.tag, SVG + "title", "the <title> must be the first child")
                    self.assertTrue((first.text or "").strip())
                    self.assertEqual(s.get("aria-labelledby"), first.get("id"))
                    for k in ("viewBox", "width", "height"):
                        self.assertTrue(s.get(k), k)
                    self.assertGreater(float(s.get("height")), 0)

    def test_ids_are_unique_within_and_across_copies(self):
        for name, fn in diagrams.POST_DIAGRAMS.items():
            with self.subTest(diagram=name):
                html = fn("x")
                wide, tall = svgs(html)
                self.assertIn("v-wide", wide.get("class"))
                self.assertIn("v-tall", tall.get("class"))
                w = {e.get("id") for e in wide.iter() if e.get("id")}
                t = {e.get("id") for e in tall.iter() if e.get("id")}
                self.assertFalse(w & t, "the wide and tall copies share ids")
                both = ids(html) + ids(fn("y"))
                self.assertEqual(len(both), len(set(both)), "two instances with different prefixes share ids")
                for ref in re.findall(r"url\(#([^)]+)\)", html):
                    self.assertIn(ref, ids(html), "a marker reference points at a missing id")

    def test_security_page_and_post_share_the_checkpoints_diagram(self):
        page = (ROOT / "security" / "index.html").read_text(encoding="utf-8")
        post = (ROOT / "writing" / "why-your-invoices-land-in-spam" / "index.html").read_text(encoding="utf-8")
        grab = lambda html: re.search(r'<figure class="fig dg dg-checkpoints">.*?</figure>', html, re.S).group(0)
        a, b = grab(page), grab(post)
        prefix = lambda html: re.search(r'aria-labelledby="([^"]+)-w-t"', html).group(1)
        self.assertNotEqual(prefix(a), prefix(b))
        self.assertEqual(a.replace(prefix(a) + "-", "P-"), b.replace(prefix(b) + "-", "P-"))
        # The pictures use the post's own words.
        for words in ("guest list?", "Is the seal", "guard do?"):
            self.assertIn(words, a)
            self.assertIn(words.split()[-1].rstrip("?"), post)

    def test_unknown_diagram_name_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            shutil.copytree(ROOT, site, ignore=shutil.ignore_patterns("node_modules", ".git", "__pycache__"))
            post = site / "content" / "writing" / "why-your-invoices-land-in-spam.md"
            post.write_text(post.read_text(encoding="utf-8") + "\n<!-- diagram: no-such-diagram -->\n",
                            encoding="utf-8", newline="\n")
            r = subprocess.run([sys.executable, "build.py"], cwd=site, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("unknown diagram 'no-such-diagram'", r.stderr + r.stdout)

    def test_preview_image_matches_its_declared_size(self):
        html = (ROOT / "security" / "index.html").read_text(encoding="utf-8")
        # the email security page is built at security/index.html, one folder down, hence ../
        tag = re.search(r'<img src="\.\./security/sample/report-page-2\.webp"[^>]*>', html).group(0)
        w, h = int(re.search(r'width="(\d+)"', tag).group(1)), int(re.search(r'height="(\d+)"', tag).group(1))
        self.assertIn('loading="lazy"', tag)
        self.assertEqual(webp_size(ROOT / "security/sample/report-page-2.webp"), (w, h))
        self.assertEqual(webp_size(ROOT / "security/sample/report-page-2@2x.webp"), (2 * w, 2 * h))


if __name__ == "__main__":
    unittest.main()
