"""Static checks on the built pages. Run: python3 tests/check_site.py

Every internal link and asset resolves, every #fragment exists, every page
carries the same security policy and head links, nothing is inline, the sitemap
is complete, generated files use LF line endings, the copy has no em dashes,
every SVG is labelled or hidden and takes its colours from site.css, and every
image reserves its space.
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
                errors.append(f"duplicate id {a['id']} (ids must be unique on a page)")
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

# Every page must carry the same boot script, so one CSP hash covers the site.
if len({s for pg in parsed.values() for s in pg.scripts}) > 1:
    errors.append("the inline head script differs between pages")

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
    if len(pg.scripts) != 1:
        errors.append(f"{rel}: expected one inline script (the theme and motion boot), found {len(pg.scripts)}")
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
        # A script from another origin must be pinned by Subresource Integrity, and the CSP
        # must allow that exact file rather than the whole host.
        if t == "script" and urlsplit(a.get("src") or "").scheme:
            if not (a.get("integrity") or "").startswith("sha384-") or a.get("crossorigin") != "anonymous":
                errors.append(f"{rel}: third-party script {a['src']} without integrity and crossorigin=anonymous")
            if a["src"] not in re.search(r"script-src ([^;]*)", csp).group(1).split():
                errors.append(f"{rel}: CSP script-src does not name {a['src']} exactly")
    for src in re.search(r"script-src ([^;]*)", csp).group(1).split():
        if src.startswith("https://") and not urlsplit(src).path.strip("/"):
            errors.append(f"{rel}: CSP script-src allows a whole host ({src}); name the file")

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

# Every page carries the same policy, except that contact.html may add a frame-src for the booking
# calendar, and only for the origins its iframes load. No other page may frame anything.
csp_of = {p.relative_to(ROOT).as_posix(): re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', p.read_text()).group(1)
          for p in PAGES}
base_csp = csp_of["index.html"]
if "frame-src" in base_csp:
    errors.append("the site-wide CSP must not have frame-src")
for rel, csp in csp_of.items():
    frames = [a for t, a in parsed[ROOT / rel].tags if t == "iframe"]
    if rel != "contact.html":
        if csp != base_csp:
            errors.append(f"{rel}: CSP differs from the site-wide policy")
        if frames:
            errors.append(f"{rel}: only contact.html may contain an iframe")
        continue
    origins = sorted({f"{urlsplit(a.get('src') or '').scheme}://{urlsplit(a.get('src') or '').netloc}" for a in frames})
    want = base_csp + ("; frame-src " + " ".join(origins) if frames else "")
    if csp != want:
        errors.append(f"contact.html: CSP must be the site-wide policy plus exactly frame-src for its iframes ({want!r})")
    for a in frames:
        if not (a.get("title") or "").strip():
            errors.append("contact.html: <iframe> without a title")
        if a.get("loading") != "lazy":
            errors.append('contact.html: <iframe> without loading="lazy"')
        if urlsplit(a.get("src") or "").scheme != "https":
            errors.append(f"contact.html: <iframe> src must be https: {a.get('src')}")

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

# Images and diagrams. Every <svg> is either hidden from screen readers or labelled by a non-empty
# <title> that is its first child; diagrams reserve their space; colours come only from classes
# defined in site.css (a fill or stroke attribute may only be none or currentColor); every <img>
# reserves its space and its files exist.
css_classes = set(re.findall(r"\.([A-Za-z][\w-]*)", re.sub(r"url\([^)]*\)", "", css)))
LITERAL_OK = {"none", "currentColor"}


class Svgs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.svgs, self.stack, self._title = [], [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "svg" and not self.stack:
            self.svgs.append({"attrs": a, "first": None, "title_id": None, "title": "", "classes": set(), "colours": []})
        if not self.stack and tag != "svg":
            return
        cur = self.svgs[-1]
        if len(self.stack) == 1 and cur["first"] is None:
            cur["first"] = tag
            if tag == "title":
                cur["title_id"], self._title = a.get("id"), cur
        cur["classes"].update((a.get("class") or "").split())
        for k in ("fill", "stroke", "stop-color", "color"):
            if k in a and a[k] not in LITERAL_OK:
                cur["colours"].append(f'{k}="{a[k]}"')
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        if tag == "title":
            self._title = None

    def handle_data(self, data):
        if self._title is not None:
            self._title["title"] += data


for p in PAGES:
    rel = p.relative_to(ROOT).as_posix()
    sv = Svgs()
    sv.feed(p.read_text(encoding="utf-8"))
    for i, g in enumerate(sv.svgs):
        a = g["attrs"]
        name = f"{rel}: <svg> #{i + 1} ({a.get('aria-labelledby') or a.get('class') or 'no class'})"
        if a.get("aria-hidden") != "true":
            if a.get("role") != "img":
                errors.append(f'{name}: needs role="img" or aria-hidden="true"')
            if g["first"] != "title" or not g["title"].strip():
                errors.append(f"{name}: its first child must be a non-empty <title>")
            elif not a.get("aria-labelledby") or a["aria-labelledby"] != g["title_id"]:
                errors.append(f"{name}: aria-labelledby must point at its <title>")
        if "diagram" in (a.get("class") or "").split():
            for k in ("viewbox", "width", "height"):
                if not a.get(k):
                    errors.append(f"{name}: no {k}, so its space is not reserved")
        for c in g["colours"]:
            errors.append(f"{name}: literal colour {c}; use a class from site.css")
        for c in sorted(g["classes"] - css_classes):
            errors.append(f"{name}: class {c} is not defined in site.css")
    for t, a in parsed[p].tags:
        if t != "img":
            continue
        for k in ("width", "height", "loading"):
            if not a.get(k):
                errors.append(f"{rel}: <img src={a.get('src')}> has no {k}")
        for src in [x.strip().split()[0] for x in (a.get("srcset") or "").split(",") if x.strip()]:
            if not (p.parent / unquote(src)).resolve().exists():
                errors.append(f"{rel}: srcset file {src} not found")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"checked {len(PAGES)} pages: links, fragments, CSP, metadata, sitemap all fine")
