"""Checks the Cal.com booking link: with CALCOM set in build.py, the email security page,
the contact page and the Ctrl K menu on every page link to the booking page; with it
unset, no page mentions Cal.com at all, so an unset username never ships a broken link.

It copies the site to a temporary folder, sets CALCOM there, and builds the copy.
Run: python -m unittest discover -s tests -p "test_*.py"
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = "zqxv-test-user"
URL = f"https://cal.com/{USER}"


def pages(site):
    return {p.relative_to(site).as_posix(): p.read_text(encoding="utf-8")
            for p in site.rglob("*.html") if "node_modules" not in p.parts}


class BookingTest(unittest.TestCase):
    def build(self, value):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        site = Path(tmp.name) / "site"
        shutil.copytree(ROOT, site, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        src = (site / "build.py").read_text(encoding="utf-8")
        src, n = re.subn(r"^CALCOM = .*$", f"CALCOM = {value}", src, count=1, flags=re.M)
        self.assertEqual(n, 1, "build.py has no CALCOM line")
        (site / "build.py").write_text(src, encoding="utf-8", newline="\n")
        subprocess.run([sys.executable, "build.py"], cwd=site, check=True, capture_output=True)
        return pages(site)

    def test_link_appears_where_clients_look(self):
        built = self.build(f'"{USER}"')
        link = f'<a href="{URL}">'
        self.assertIn(link + "Book a call</a>", built["security.html"])
        self.assertIn(link + "book a call</a>", built["contact.html"])
        for name, html in built.items():
            menu = html[html.index('<dialog class="cmdk"'):]
            self.assertIn(f'<a href="{URL}" data-k=', menu, name)

    def test_unset_leaves_no_trace(self):
        for name, html in self.build("None").items():
            self.assertNotIn("cal.com", html.lower(), name)

    def test_bad_value_stops_the_build(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.build('"https://cal.com/someone"')


if __name__ == "__main__":
    unittest.main()
