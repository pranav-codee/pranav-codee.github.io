"""Static checks on the built pages. Run: python3 tests/check_site.py

Every internal link and asset resolves, every #fragment exists, every page
carries the same security policy and head links, nothing is inline, the sitemap
is complete, generated files use LF line endings, and the copy has no em dashes.
"""
import base64
import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted(p for p in ROOT.rglob("*.html") if "node_modules" not in p.parts)
errors = []


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs, self.ids, self.tags, self.inline = [], set(), [], []
        self.in_head, self.title, self._t = False, "", False
        self.scripts, self._s = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        if "id" in a:
            if a["id"] in self.ids:
                errors.append(f"duplicate id {a['id']}")
            self.ids.add(a["id"])
        for k in ("href", "src"):
            if k in a and tag not in ("base",):
                self.refs.append(a[k])
        if "style" in a:
            self.inline.append(f"style attribute on <{tag}>")
        if any(k.startswith("on") for k in a):
            self.inline.append(f"event handler attribute on <{tag}>")
        if tag == "script" and "src" not in a:
            self._s = ""
        if tag == "style":
            self.inline.append("inline <style>")
        if tag == "title":
            self._t = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._t = False
        if tag == "script" and self._s is not None:
            self.scripts.append(self._s)
            self._s = None

    def handle_data(self, data):
        if self._s is not None:
            self._s += data
        if self._t:
            self.title += data


parsed = {}
for p in PAGES:
    pg = Page()
    pg.feed(p.read_text(encoding="utf-8"))
    parsed[p] = pg

titles = {}
for p, pg in parsed.items():
    rel = p.relative_to(ROOT).as_posix()
    for msg in pg.inline:
        errors.append(f"{rel}: {msg} (blocked by the CSP)")
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', p.read_text()).group(1)
    for code in pg.scripts:
        digest = "sha256-" + base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
        if f"'{digest}'" not in csp:
            errors.append(f"{rel}: inline <script> whose hash the CSP does not allow")
    metas = [a for t, a in pg.tags if t == "meta"]
    if not pg.tags or pg.tags[0][0] != "html" or pg.tags[0][1].get("lang") != "en-IN":
        errors.append(f"{rel}: <html lang> missing")
    head = [t for t in pg.tags[:4]]
    if not any(a.get("http-equiv") == "Content-Security-Policy" for t, a in head):
        errors.append(f"{rel}: CSP meta must come straight after the charset")
    if not any(a.get("name") == "description" and a.get("content") for a in metas):
        errors.append(f"{rel}: no meta description")
    if pg.title in titles:
        errors.append(f"{rel}: same <title> as {titles[pg.title]}")
    titles[pg.title] = rel
    if rel != "404.html" and not any(t == "link" and a.get("rel") == "canonical" for t, a in pg.tags):
        errors.append(f"{rel}: no canonical link")
    links = {(a.get("rel"), a.get("type")) for t, a in pg.tags if t == "link"}
    for want in [("alternate", "application/atom+xml"), ("manifest", None), ("apple-touch-icon", None)]:
        if want not in links:
            errors.append(f"{rel}: no <link rel={want[0]}> in the head")
    for t, a in pg.tags:
        if t == "a" and a.get("target") == "_blank" and "noopener" not in (a.get("rel") or ""):
            errors.append(f"{rel}: target=_blank without rel=noopener")
        if t == "img" and "alt" not in a:
            errors.append(f"{rel}: <img> without alt")

    for ref in pg.refs:
        u = urlsplit(ref)
        if u.scheme in ("http", "https", "mailto"):
            if u.scheme == "http":
                errors.append(f"{rel}: insecure link {ref}")
            continue
        if u.scheme:
            errors.append(f"{rel}: unexpected link scheme {ref}")
            continue
        if not u.path:
            target = p
        elif u.path.startswith("/"):
            target = ROOT / unquote(u.path.lstrip("/"))
        else:
            target = (p.parent / unquote(u.path)).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            errors.append(f"{rel}: broken link {ref}")
            continue
        if u.fragment and target.suffix == ".html" and u.fragment not in parsed[target].ids:
            errors.append(f"{rel}: #{u.fragment} not found in {target.relative_to(ROOT)}")

csps = {re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', p.read_text()).group(1) for p in PAGES}
if len(csps) != 1:
    errors.append("pages carry different CSPs")

sitemap = (ROOT / "sitemap.xml").read_text()
for p in PAGES:
    rel = p.relative_to(ROOT).as_posix()
    loc = "https://pranav-codee.github.io/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
    if rel != "404.html" and f"<loc>{loc}</loc>" not in sitemap:
        errors.append(f"sitemap.xml is missing {rel}")

css = (ROOT / "assets/site.css").read_text()
for font in re.findall(r"url\(([^)]+)\)", css):
    if not (ROOT / "assets" / font).exists():
        errors.append(f"site.css: missing font {font}")

# Generated text must have LF line endings, so a build on Windows matches CI.
generated = PAGES + [ROOT / f for f in ("sitemap.xml", "robots.txt", "site.webmanifest", "writing/feed.xml",
                                        "assets/favicon.svg", "security/sample/data.json")]
for f in generated:
    if f.exists() and b"\r" in f.read_bytes():
        errors.append(f"{f.relative_to(ROOT).as_posix()}: contains CR characters; write text files with newline=\"\\n\"")

# House style: no em dashes in pages or in the Markdown they come from.
for f in PAGES + sorted((ROOT / "content").rglob("*.md")):
    if "\u2014" in f.read_text(encoding="utf-8"):
        errors.append(f"{f.relative_to(ROOT).as_posix()}: contains an em dash")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"checked {len(PAGES)} pages: links, fragments, CSP, metadata, sitemap all fine")
