"""Proves that a post marked "draft: true" stays out of the built site: no page, and no
mention on the home page, the writing index, the feed, the sitemap or the Ctrl K menu.

It copies the site to a temporary folder, adds a draft with a title and slug that appear
nowhere else, builds there, and searches every generated file. It then publishes the same
post and checks that it does appear, so the search is known to work.
Run: python -m unittest discover -s tests -p "test_*.py"
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TITLE = "Zqxv draft marker post"
SLUG = "zqxv-draft-marker"
POST = f"""---
title: {TITLE}
slug: {SLUG}
date: 2026-11-28
description: A post used only by tests/test_drafts.py.
draft: {{draft}}
---

Body text for the draft test.
"""
OUTPUT = ["index.html", "projects/index.html", "security/index.html", "contact/index.html", "404.html", "sitemap.xml",
          "writing/index.html", "writing/feed.xml"]


class DraftTest(unittest.TestCase):
    def build(self, draft, folder=None):
        # A draft lives in content/drafts/ and a published post in content/writing/, as build.py requires.
        folder = folder or ("drafts" if draft == "true" else "writing")
        for d in ("drafts", "writing"):
            (self.site / "content" / d / "zz-draft-test.md").unlink(missing_ok=True)
        (self.site / "content" / folder).mkdir(exist_ok=True)
        (self.site / "content" / folder / "zz-draft-test.md").write_text(POST.format(draft=draft), encoding="utf-8",
                                                                         newline="\n")
        subprocess.run([sys.executable, "build.py"], cwd=self.site, check=True, capture_output=True)
        # Every built page carries the Ctrl K menu, so checking all of them covers the menu too.
        # Posts are built at writing/<slug>/index.html, with a redirect stub at the old writing/<slug>.html.
        files = OUTPUT + [p.relative_to(self.site).as_posix() for p in self.site.glob("writing/*.html")]
        files += [p.relative_to(self.site).as_posix() for p in self.site.glob("writing/*/index.html")]
        return {f: (self.site / f).read_text(encoding="utf-8") for f in set(files)}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.site = Path(self.tmp.name) / "site"
        shutil.copytree(ROOT, self.site, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_draft_is_left_out_everywhere(self):
        built = self.build("true")
        self.assertFalse((self.site / "writing" / SLUG).exists())
        self.assertFalse((self.site / "writing" / f"{SLUG}.html").exists())
        for name, text in built.items():
            self.assertNotIn(SLUG, text, name)
            self.assertNotIn(TITLE, text, name)

    def test_published_post_appears_everywhere(self):
        built = self.build("false")
        self.assertTrue((self.site / "writing" / SLUG / "index.html").exists())
        # the old .html address redirects to the post's folder
        self.assertIn(f'<meta http-equiv="refresh" content="0; url={SLUG}/">', built[f"writing/{SLUG}.html"])
        for name in ("index.html", "writing/index.html", "writing/feed.xml", "sitemap.xml", "contact/index.html"):
            self.assertIn(SLUG, built[name], name)
        self.assertIn(f"/writing/{SLUG}/</loc>", built["sitemap.xml"])
        self.assertNotIn(f"{SLUG}.html", built["sitemap.xml"])

    def test_unpublishing_removes_the_old_page(self):
        self.build("false")
        self.build("true")
        self.assertFalse((self.site / "writing" / SLUG).exists())
        self.assertFalse((self.site / "writing" / f"{SLUG}.html").exists())

    def test_draft_in_the_public_folder_stops_the_build(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.build("true", folder="writing")

    def test_published_post_in_the_drafts_folder_stops_the_build(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.build("false", folder="drafts")

    def test_drafts_folder_is_ignored_by_git(self):
        self.assertIn("content/drafts/", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())

    def test_no_committed_post_is_a_draft(self):
        for md in (ROOT / "content" / "writing").glob("*.md"):
            head = md.read_text(encoding="utf-8").split("\n---\n", 1)[0]
            self.assertNotIn("\ndraft: true", head, md.name)

    def test_real_drafts_are_not_built(self):
        for md in (ROOT / "content" / "drafts").glob("*.md"):
            head = md.read_text(encoding="utf-8").split("\n---\n", 1)[0]
            slug = next(l.split(": ", 1)[1] for l in head.splitlines() if l.startswith("slug: "))
            self.assertFalse((ROOT / "writing" / slug).exists(), slug)
            self.assertFalse((ROOT / "writing" / f"{slug}.html").exists(), slug)
            self.assertNotIn(slug, (ROOT / "writing" / "feed.xml").read_text(encoding="utf-8"))
            self.assertNotIn(slug, (ROOT / "sitemap.xml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
