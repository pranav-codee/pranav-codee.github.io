"""Checks Cal.com booking: with CALCOM set in build.py to a https://cal.com/ URL, the contact page
(contact/index.html) shows the booking calendar in an iframe, with a plain link to the booking page in
its heading row, and only the contact page's CSP allows framing Cal.com; the email security page and
the Ctrl K menu on every page link to contact/#book.
With CALCOM unset, no page mentions Cal.com, frames anything or links to #book.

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
URL = "https://cal.com/zqxv-test-user/call"


def pages(site):
    # Every built page, leaving out the redirect stubs at the old .html addresses.
    out = {p.relative_to(site).as_posix(): p.read_text(encoding="utf-8")
           for p in site.rglob("*.html") if "node_modules" not in p.parts}
    return {k: v for k, v in out.items() if 'http-equiv="refresh"' not in v}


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

    def test_calendar_and_links_with_a_url(self):
        built = self.build(f'"{URL}"')
        contact = built["contact/index.html"]
        # the calendar sits on the contact page, under a "Book a call" heading whose row carries the plain link as a
        # fallback, above the frame, so it stays visible if Cal.com is blocked
        self.assertIn(f'<div class="lead-row"><h2 class="lead" id="book">Book a call</h2><a class="lead-link" href="{URL}">Open the booking page</a></div>', contact)
        self.assertRegex(contact, r'<iframe src="' + re.escape(URL + "?layout=month_view") + r'" title="[^"]+" loading="lazy" data-cal sandbox="[^"]+"></iframe>')
        self.assertLess(contact.index("Open the booking page"), contact.index("<iframe"))
        self.assertEqual(contact.count("Open the booking page"), 1)
        self.assertLess(contact.index('id="book"'), contact.index('id="write"'))
        self.assertIn('<h2 class="lead" id="write">Or write</h2>', contact)
        # Security and the Ctrl K menu go to the calendar, not to Cal.com
        self.assertIn('<a href="../contact/#book">Book a call</a>', built["security/index.html"])
        for name, html in built.items():
            menu = html[html.index('<dialog class="cmdk"'):]
            self.assertRegex(menu, r'<a href="(\.\./|/)*contact/#book" data-k="[^"]*">Book a call</a>', name)
            self.assertNotIn(f'<a href="{URL}"', menu, name)
        # only the contact page may frame anything, and only Cal.com
        for name, html in built.items():
            csp = re.search(r'Content-Security-Policy" content="([^"]+)"', html).group(1)
            if name == "contact/index.html":
                self.assertTrue(csp.endswith("; frame-src https://cal.com"), csp)
            else:
                self.assertNotIn("frame-src", csp, name)
                self.assertNotIn("<iframe", html, name)

    def test_unset_leaves_no_trace(self):
        for name, html in self.build("None").items():
            self.assertNotIn("cal.com", html.lower(), name)
            self.assertNotIn("frame-src", html, name)
            self.assertNotIn("<iframe", html, name)
            self.assertNotIn("#book", html, name)
        self.assertIn('<h2 class="lead" id="write">Write</h2>', self.build("None")["contact/index.html"])

    def test_bad_value_stops_the_build(self):
        for bad in ('"https://evil.example/someone"', '"cal.com/someone"', '"https://cal.com/a/b/c"', '"http://cal.com/someone"'):
            with self.subTest(bad=bad), self.assertRaises(subprocess.CalledProcessError):
                self.build(bad)

    def test_live_value_is_the_booking_page(self):
        self.assertRegex((ROOT / "build.py").read_text(encoding="utf-8"), r'(?m)^CALCOM = "https://cal\.com/pranavhnair/call"$')


if __name__ == "__main__":
    unittest.main()
