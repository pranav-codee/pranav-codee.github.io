"""Static checks on the built pages. Run: python3 tests/check_site.py

Every internal link and asset resolves, every #fragment exists, every page
carries the same security policy and head links, nothing is inline, the sitemap
is complete, generated files use LF line endings, the copy has no em dashes,
every SVG is labelled or hidden and takes its colours from site.css, and every
image reserves its space.

Pages live at folder addresses (projects/epic/ is projects/epic/index.html). Each old .html address
is a redirect stub: a tiny page with a meta refresh to the new address, checked separately. No page
links to a .html page or to index.html, and no canonical, Open Graph, microdata, sitemap or feed
URL ends in .html, apart from 404.html.

Every enquiry button has Gmail and Outlook compose links carrying the same recipient, subject
and body as its mailto link, and every link opening another site in a new tab is noopener noreferrer.
"""
import base64
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://pranav-codee.github.io/"
PAGES = sorted(p for p in ROOT.rglob("*.html") if "node_modules" not in p.parts)
errors = []
REFRESH = re.compile(r'<meta http-equiv="refresh" content="0; url=([^"]+)">')
STUBS = {p for p in PAGES if REFRESH.search(p.read_text(encoding="utf-8"))}


def html_path(url):
    """True if a URL's path names a .html page other than 404.html (fragment and query ignored)."""
    path = urlsplit(url).path
    return path.endswith(".html") and not path.endswith("/404.html") and path != "404.html"


def canonical_of(pg):
    return next((a.get("href") for t, a in pg.tags if t == "link" and a.get("rel") == "canonical"), None)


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
if len({s for p, pg in parsed.items() if p not in STUBS for s in pg.scripts}) > 1:
    errors.append("the inline head script differs between pages")

titles = {}
for p, pg in parsed.items():
    rel = p.relative_to(ROOT).as_posix()
    for msg in pg.inline:
        errors.append(f"{rel}: {msg} (blocked by the CSP)")
    if pg.title in titles:
        errors.append(f"{rel}: same <title> as {titles[pg.title]}")
    titles[pg.title] = rel
    if p in STUBS:
        # A redirect stub: CSP first, no script, noindex, and a refresh, a plain link and a canonical
        # that all name the same existing page, which is not itself a stub.
        text = p.read_text(encoding="utf-8")
        to = REFRESH.search(text).group(1)
        if pg.scripts or any(t == "script" for t, a in pg.tags):
            errors.append(f"{rel}: a redirect stub must have no script")
        if not pg.tags or pg.tags[0][0] != "html" or pg.tags[0][1].get("lang") != "en-IN":
            errors.append(f"{rel}: <html lang> missing")
        if not any(a.get("http-equiv") == "Content-Security-Policy" for t, a in pg.tags[:4]):
            errors.append(f"{rel}: CSP meta must come straight after the charset")
        if not any(t == "meta" and a.get("name") == "robots" and a.get("content") == "noindex" for t, a in pg.tags):
            errors.append(f"{rel}: a redirect stub must be noindex")
        target = (p.parent / to).resolve() / "index.html"
        if urlsplit(to).scheme or not to.endswith("/") or not target.exists():
            errors.append(f"{rel}: redirects to {to}, which is not a page folder on this site")
        elif target in STUBS:
            errors.append(f"{rel}: redirects to another redirect")
        else:
            if [a.get("href") for t, a in pg.tags if t == "a"] != [to]:
                errors.append(f"{rel}: its one plain link must go to {to}")
            if canonical_of(pg) != canonical_of(parsed[target]):
                errors.append(f"{rel}: canonical {canonical_of(pg)} is not the new page's {canonical_of(parsed[target])}")
        continue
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
    # Canonical, Open Graph, microdata and head-link URLs use the folder addresses.
    for t, a in pg.tags:
        urls = []
        if t == "meta" and re.match(r"(https?:)?/|\.", a.get("content") or ""):
            urls.append(a["content"])
        if t == "link" or "itemprop" in a:
            urls += [a[k] for k in ("href", "content") if a.get(k)]
        for u in urls:
            if html_path(u) or urlsplit(u).path.endswith("index.html"):
                errors.append(f"{rel}: <{t}> URL {u} names a .html file; use the folder address")
    if rel != "404.html" and not any(t == "link" and a.get("rel") == "canonical" for t, a in pg.tags):
        errors.append(f"{rel}: no canonical link")
    links = {(a.get("rel"), a.get("type")) for t, a in pg.tags if t == "link"}
    for want in [("alternate", "application/atom+xml"), ("manifest", None), ("apple-touch-icon", None)]:
        if want not in links:
            errors.append(f"{rel}: no <link rel={want[0]}> in the head")
    # A link that opens a new tab must not hand the site to the new page (noopener); one to another site
    # must not tell it which page the visitor came from either (noreferrer).
    for t, a in pg.tags:
        if t == "a" and a.get("target") == "_blank":
            tokens = set((a.get("rel") or "").split())
            need = {"noopener", "noreferrer"} if urlsplit(a.get("href") or "").scheme in ("http", "https") else {"noopener"}
            if not need <= tokens:
                errors.append(f"{rel}: target=_blank link {a.get('href', '')[:60]} needs rel=\"{' '.join(sorted(need))}\"")
    # Every enquiry button has Gmail and Outlook compose links after it, and all three carry the same
    # recipient, subject and body. The k-th button pairs with the k-th Gmail and Outlook links.
    email = next((a.get("data-email") for t, a in pg.tags if t == "body"), None)
    mailtos = [a["href"] for t, a in pg.tags if t == "a" and "data-enquiry" in a]
    webs = {k: [a["href"] for t, a in pg.tags if t == "a" and a.get("data-enquiry-web") == k] for k in ("gmail", "outlook")}
    for k, hrefs in webs.items():
        if len(hrefs) != len(mailtos):
            errors.append(f"{rel}: {len(mailtos)} enquiry buttons but {len(hrefs)} {k} links")
    for i, m in enumerate(mailtos):
        mu = urlsplit(m)
        q = dict(x.split("=", 1) for x in mu.query.split("&"))
        want = (email, unquote(q.get("subject", "")), unquote(q.get("body", "")))
        if mu.scheme != "mailto" or mu.path != email:
            errors.append(f"{rel}: enquiry button {i + 1} does not mail {email}")
        for k, base, subj in (("gmail", "https://mail.google.com/mail/", "su"),
                              ("outlook", "https://outlook.live.com/mail/0/deeplink/compose", "subject")):
            if i >= len(webs[k]):
                continue
            wu = urlsplit(webs[k][i])
            wq = dict(x.split("=", 1) for x in wu.query.split("&"))
            got = (unquote(wq.get("to", "")), unquote(wq.get(subj, "")), unquote(wq.get("body", "")))
            if f"{wu.scheme}://{wu.netloc}{wu.path}" != base:
                errors.append(f"{rel}: {k} link {i + 1} is not a {k} compose link")
            if got != want:
                errors.append(f"{rel}: {k} link {i + 1} does not carry the enquiry button's recipient, subject and body")
            if "%0D%0A" not in webs[k][i]:
                errors.append(f"{rel}: {k} link {i + 1} body has no %0D%0A line breaks")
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
        if html_path(ref) or u.path.endswith("index.html"):
            errors.append(f"{rel}: links to {ref}; link to the page's folder address instead")
        elif target in STUBS:
            errors.append(f"{rel}: links to the redirect stub {ref}")
        if u.fragment and target.suffix == ".html" and u.fragment not in parsed[target].ids:
            errors.append(f"{rel}: #{u.fragment} not found in {target.relative_to(ROOT)}")

# Every page carries the same policy, except that the contact page may add a frame-src for the booking
# calendar, and only for the origins its iframes load. No other page may frame anything.
csp_of = {p.relative_to(ROOT).as_posix(): re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', p.read_text()).group(1)
          for p in PAGES}
base_csp = csp_of["index.html"]
if "frame-src" in base_csp:
    errors.append("the site-wide CSP must not have frame-src")
for rel, csp in csp_of.items():
    frames = [a for t, a in parsed[ROOT / rel].tags if t == "iframe"]
    if rel != "contact/index.html":
        if csp != base_csp:
            errors.append(f"{rel}: CSP differs from the site-wide policy")
        if frames:
            errors.append(f"{rel}: only the contact page may contain an iframe")
        continue
    origins = sorted({f"{urlsplit(a.get('src') or '').scheme}://{urlsplit(a.get('src') or '').netloc}" for a in frames})
    want = base_csp + ("; frame-src " + " ".join(origins) if frames else "")
    if csp != want:
        errors.append(f"contact/index.html: CSP must be the site-wide policy plus exactly frame-src for its iframes ({want!r})")
    for a in frames:
        if not (a.get("title") or "").strip():
            errors.append("contact/index.html: <iframe> without a title")
        if a.get("loading") != "lazy":
            errors.append('contact/index.html: <iframe> without loading="lazy"')
        if urlsplit(a.get("src") or "").scheme != "https":
            errors.append(f"contact/index.html: <iframe> src must be https: {a.get('src')}")

sitemap = (ROOT / "sitemap.xml").read_text()
locs = re.findall(r"<loc>([^<]+)</loc>", sitemap)
for p in PAGES:
    rel = p.relative_to(ROOT).as_posix()
    loc = SITE + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
    if p in STUBS:
        if loc in locs:
            errors.append(f"sitemap.xml lists the redirect stub {rel}")
    elif rel != "404.html" and loc not in locs:
        errors.append(f"sitemap.xml is missing {rel}")
for loc in locs:
    if not loc.startswith(SITE) or not loc.endswith("/"):
        errors.append(f"sitemap.xml: {loc} is not a folder address on the site")

# The feed links each post at its folder address, and its content resolves against that address.
feed = (ROOT / "writing" / "feed.xml").read_text(encoding="utf-8")
for u in re.findall(r'<link href="([^"]+)"', feed) + re.findall(r"<id>([^<]+)</id>", feed) + re.findall(r'xml:base="([^"]+)"', feed):
    if html_path(u) or u.endswith("index.html"):
        errors.append(f"writing/feed.xml: {u} names a .html file")
for base, content in re.findall(r'<content type="html" xml:base="([^"]+)">(.*?)</content>', feed, re.S):
    for ref in re.findall(r"href=&quot;(.*?)&quot;", content):
        u = urlsplit(ref)
        if u.scheme:
            continue
        if html_path(ref) or u.path.endswith("index.html"):
            errors.append(f"writing/feed.xml: link {ref} names a .html file")
        local = (ROOT / urlsplit(base).path.lstrip("/") / u.path).resolve()
        if u.path and not (local / "index.html" if u.path.endswith("/") else local).exists():
            errors.append(f"writing/feed.xml: link {ref} from {base} does not resolve")

# The web manifest: start URL and scope are the site root, and every icon exists.
manifest = json.loads((ROOT / "site.webmanifest").read_text(encoding="utf-8"))
for k in ("start_url", "scope"):
    if manifest.get(k) not in ("/", "./"):
        errors.append(f"site.webmanifest: {k} must be / (not index.html), is {manifest.get(k)!r}")
for icon in manifest.get("icons", []):
    if not (ROOT / icon["src"].lstrip("/")).exists():
        errors.append(f"site.webmanifest: icon {icon['src']} not found")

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
print(f"checked {len(PAGES) - len(STUBS)} pages and {len(STUBS)} redirect stubs: links, fragments, CSP, metadata, sitemap, feed all fine")
