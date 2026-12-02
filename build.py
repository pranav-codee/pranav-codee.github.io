"""Generates every page of the site from one shared layout.

Run `python3 build.py` after changing anything in this file. The output is
committed, and CI fails if the committed pages differ from a fresh build.

Everything a page shows, including the toyDB chart, the writing section and the
sample dashboard, is rendered here, so pages read correctly without JavaScript.
assets/site.js adds the theme switch, the Ctrl K menu, the clock and the domain
checker.

Every text file is written with LF line endings, so a build on Windows matches
the build in CI byte for byte.
"""
import base64
import hashlib
import json
import math
import posixpath
import re
from datetime import date
from html import escape
from pathlib import Path

import markdown

import diagrams
from enquiry import MAILTO_MAX, enquiry_gmail, enquiry_mailto, enquiry_outlook

ROOT = Path(__file__).parent
SITE = "https://pranav-codee.github.io"
REPO = "https://github.com/pranav-codee/pranav-codee.github.io"
EMAIL = "pranavnair1256@gmail.com"
LINKEDIN = "https://www.linkedin.com/in/pranav-nair-657518313"
GITHUB = "https://github.com/pranav-codee"
AUTHOR = "Pranav H Nair"

# Optional GoatCounter analytics. None loads nothing and leaves the CSP as it is.
# Set it to your GoatCounter site code (the "mysite" in mysite.goatcounter.com)
# to load GoatCounter's script and allow exactly the hosts its CSP guide lists:
# https://www.goatcounter.com/help/csp
GOATCOUNTER_CODE = "pranavnair"
# A pinned version of GoatCounter's script with Subresource Integrity, so a change
# to the file on gc.zgo.at can't run on this site. The hash is the one published
# at goatcounter.com/help/countjs-versions, checked against the live file. The CSP
# allows this one file, not the whole host.
GOATCOUNTER_JS = "https://gc.zgo.at/count.v5.js"
GOATCOUNTER_SRI = "sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ"

# Cal.com booking page, as a full URL: https://cal.com/<username> or
# https://cal.com/<username>/<event>. None shows no booking links anywhere.
# It is a plain link out to Cal.com, not an embed, so the CSP doesn't change.
CALCOM = "https://cal.com/pranavhnair/call"
if CALCOM is not None and not re.fullmatch(r"https://cal\.com/[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)?", CALCOM):
    raise SystemExit('CALCOM must look like "https://cal.com/username" or "https://cal.com/username/event"')
CAL_URL = CALCOM
# The booking page shown inline on the contact page (contact/), in a plain iframe with no Cal.com script. It is the
# normal booking page: Cal.com's /embed route stays blank without its embed.js handshake. Cal.com shows
# the month and the times side by side when the frame is at least 769 px wide inside, and its stacked
# phone layout below that, so site.css widens the frame past the 688 px column on screens that fit it.
# site.js adds theme= to match the site's theme switch.
CAL_FRAME = f"{CALCOM}?layout=month_view" if CALCOM else None


def write(path, text):
    """Write a text file with LF line endings on every platform."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)

# Applies a saved theme before the first paint, so a dark-theme visitor never
# sees a flash of the light page. It is the only inline script, and the CSP
# below allows exactly this text by its hash. Unless the visitor asks for reduced
# motion, it also adds the dc-wait class, which keeps the home page name hidden
# until site.js starts the decrypt effect; site.css shows the name after 1.2 s
# anyway, in case site.js never runs.
THEME_BOOT = ('try{var t=localStorage.getItem("theme");'
              'if(t==="dark"||t==="light")document.documentElement.dataset.theme=t}catch(e){}'
              'try{if(!matchMedia("(prefers-reduced-motion: reduce)").matches)'
              'document.documentElement.classList.add("dc-wait")}catch(e){}')
THEME_HASH = "sha256-" + base64.b64encode(hashlib.sha256(THEME_BOOT.encode()).digest()).decode()

# Only the DNS-over-HTTPS resolvers are third parties, plus GoatCounter when it
# is switched on. Fonts are self-hosted, so an outage at a font CDN can't block
# rendering. manifest-src is needed because default-src is 'none'.
if GOATCOUNTER_CODE is not None and not re.fullmatch(r"[a-z0-9-]+", GOATCOUNTER_CODE):
    raise SystemExit("GOATCOUNTER_CODE must be the site code only, such as mysite")
_script_src = f"'self' '{THEME_HASH}'"
# 'self' lets tools that read the site from inside the page, such as Lighthouse's
# robots.txt check, fetch same-origin files; the site's own scripts never need it.
_connect_src = "'self' https://dns.google https://cloudflare-dns.com"
ANALYTICS = ""
if GOATCOUNTER_CODE:
    _count = f"https://{GOATCOUNTER_CODE}.goatcounter.com/count"
    _script_src += " " + GOATCOUNTER_JS
    _connect_src += " " + _count
    ANALYTICS = (f'\n<script data-goatcounter="{_count}" async src="{GOATCOUNTER_JS}" '
                 f'crossorigin="anonymous" integrity="{GOATCOUNTER_SRI}"></script>')
CSP = (f"default-src 'none'; script-src {_script_src}; style-src 'self'; font-src 'self'; img-src 'self'; "
       f"connect-src {_connect_src}; manifest-src 'self'; base-uri 'none'; form-action 'none'")
# The contact page alone may frame the Cal.com booking page. Every other page keeps CSP exactly.
CSP_CONTACT = CSP + "; frame-src https://cal.com" if CAL_FRAME else CSP

# The pre-filled enquiry email, built by enquiry.py: a mailto link for the [data-enquiry] button, and
# Gmail and Outlook compose links under it for people with no mail app, for whom mailto does nothing.
# All three are baked in here with no domain, so they work without JavaScript; once the domain checker
# knows the domain, assets/site.js rewrites all three with it, and a test checks the two agree.
ENQUIRY_HREF = escape(enquiry_mailto(EMAIL))
assert len(enquiry_mailto(EMAIL)) < MAILTO_MAX
_NEW_TAB = '<span class="offscreen"> (opens in a new tab)</span>'
# One short line under every [data-enquiry] button. The copy button reuses wireCopyButtons in site.js,
# which unhides it; without JavaScript it stays hidden, since it couldn't do anything.
WEBMAIL = ('<p class="webmail">No mail app? Open in '
           f'<a href="{escape(enquiry_gmail(EMAIL))}" data-enquiry-web="gmail" target="_blank" rel="noopener noreferrer">Gmail{_NEW_TAB}</a> · '
           f'<a href="{escape(enquiry_outlook(EMAIL))}" data-enquiry-web="outlook" target="_blank" rel="noopener noreferrer">Outlook{_NEW_TAB}</a>'
           f'<span hidden> · <button type="button" class="linkbtn" data-copy="{EMAIL}">copy address</button>'
           ' <span class="copied mono" role="status"></span></span></p>')

MARK = ('<svg class="mark" viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="6" class="mark-bg"/>'
        '<text x="30" y="45" font-family="Arial,sans-serif" font-size="36" font-weight="700" class="mark-fg" text-anchor="middle">P</text>'
        '<rect x="44" y="46" width="8" height="8" class="mark-dot"/></svg>')
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="6" fill="#14213D"/>'
           '<text x="30" y="45" font-family="Arial,sans-serif" font-size="36" font-weight="700" fill="#F6F7F9" text-anchor="middle">P</text>'
           '<rect x="44" y="46" width="8" height="8" fill="#3D6FE0"/></svg>\n')
SUN_MOON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.8"/>'
            '<path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>')

NAV = [("projects/", "work", "projects"), ("writing/", "writing", "writing"),
       ("security/", "email security", "security"), ("contact/", "contact", "contact")]

PAGES = []  # the route of every indexable page, for the sitemap
TITLES = {}  # route -> page title, for the redirect stubs
POSTS = []  # filled from content/writing/ before any page is built


def public_url(route):
    """The canonical URL of a page: its route under the site, e.g. projects/epic/ or "" for home."""
    return SITE + "/" + route


def route_file(route):
    """The file a route is built as: a folder route is the folder's index.html, so pages are served at
    clean addresses like /projects/epic/. Only 404.html stays a plain file."""
    return route if route.endswith(".html") else route + "index.html"


def long_date(d):
    return f"{d.day} {d.strftime('%B')} {d.year}"


def short_date(d):
    return f"{d.day} {d.strftime('%b')} {d.year}"


def num(x):
    """Format SVG coordinates the same way every build: no trailing zeros."""
    return f"{x:.2f}".rstrip("0").rstrip(".")


def lead(title, tag="h2", id_=None):
    """A section title followed by a dotted rule."""
    i = f' id="{id_}"' if id_ else ""
    return f'<{tag} class="lead"{i}>{title}</{tag}>'


def cmdk(up):
    """The Ctrl K menu. Static links, so every target is checked by the link tests."""
    items = [("Home", "", "start"), ("Work", "projects/", "projects"), ("EPIC", "projects/epic/", "ticketing internship epl"),
             ("toyDB buffer management and indexing", "projects/toydb/", "database b+ tree"),
             ("MOD-U-GO", "projects/mod-u-go/", "exam proctoring"), ("Email security", "security/", "spf dkim dmarc pricing"),
             ("Check a domain", "security/#check", "dns checker"),
             ("Sample report", "security/sample/", "example deliverable pdf excel"),
             ("Sample DMARC dashboard", "security/sample/dashboard/", "chart reports"),
             ("Writing", "writing/", "blog posts articles")]
    items += [(p["title"], f"writing/{p['slug']}/", "post article") for p in POSTS]
    if CAL_URL:
        items += [("Book a call", "contact/#book", "calendar meeting schedule appointment cal.com")]
    items += [("Contact", "contact/", "email hire"), ("GitHub", GITHUB, "code source"), ("LinkedIn", LINKEDIN, "profile")]
    # Home is "./" on the home page itself, so no link is ever empty or names index.html.
    li = "".join(f'<li><a href="{h if h.startswith("http") else (up + h or "./")}" data-k="{k}">{escape(t)}</a></li>' for t, h, k in items)
    li += ('<li><button type="button" data-action="theme" data-k="dark light mode">Switch theme</button></li>'
           '<li><button type="button" data-action="copy-email" data-k="mail address">Copy email address</button></li>')
    return (f'<dialog class="cmdk" id="cmdk" aria-label="Go to a page or run an action">'
            f'<input id="cmdk-q" type="text" placeholder="Go to, or type a command" autocomplete="off" spellcheck="false" '
            f'role="combobox" aria-expanded="true" aria-controls="cmdk-list" aria-autocomplete="list" aria-label="Search pages and actions">'
            f'<!-- [html-validate-disable-next prefer-native-element: a listbox of links is the right pattern for a command menu] -->'
            f'<ul id="cmdk-list" role="listbox" aria-label="Results">{li}</ul>'
            f'<p class="cmdk-empty" id="cmdk-empty" hidden>Nothing matches.</p>'
            f'<p class="cmdk-hint mono">Enter to open, Esc to close</p></dialog>')


def page(route, key, title, desc, body, not_found=False, published=None, csp=CSP):
    """route: the address the page is served at, under the site: "" for home, "projects/epic/" for
    a page in its own folder, or "404.html". Links in body are written as {up}<route>, and {home}
    for the home page. published: a date, for a writing post. It makes the page an Open Graph article."""
    # 404.html is served for missing paths at any depth, so it needs root-absolute links.
    up = "/" if not_found else "../" * route.count("/")
    home = up or "./"
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{up}{h}"{current if k == key else ""}>{l}</a>' for h, l, k in NAV)
    url = public_url(route)
    TITLES[route] = title
    if not_found:
        seo = '<meta name="robots" content="noindex">'
    else:
        og_type = '<meta property="og:type" content="website">\n'
        if published:
            og_type = ('<meta property="og:type" content="article">\n'
                       f'<meta property="article:published_time" content="{published.isoformat()}">\n'
                       f'<meta property="article:author" content="{AUTHOR}">\n')
        seo = (f'<link rel="canonical" href="{url}">\n<meta property="og:url" content="{url}">\n'
               f'<meta property="og:title" content="{escape(title)}">\n<meta property="og:description" content="{escape(desc)}">\n'
               f'{og_type}<meta property="og:site_name" content="Pranav H Nair">\n'
               f'<meta property="og:image" content="{SITE}/assets/og.png">\n<meta property="og:image:width" content="1200">\n'
               '<meta property="og:image:height" content="630">\n'
               '<meta property="og:image:alt" content="Pranav H Nair. Computer science, IIT Jodhpur. Backend systems and security.">\n'
               '<meta name="twitter:card" content="summary_large_image">')
        PAGES.append(route)
    html = f"""<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<script>{THEME_BOOT}</script>
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc)}">
{seo}
<meta name="theme-color" content="#FAF8F5" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{up}assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}assets/apple-touch-icon.png">
<link rel="manifest" href="{up}site.webmanifest">
<link rel="alternate" type="application/atom+xml" title="Writing by Pranav H Nair" href="{up}writing/feed.xml">
<link rel="preload" href="{up}assets/fonts/archivo-latin-400-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/site.css">
<script src="{up}assets/site.js" defer></script>{ANALYTICS}
</head>
<body data-email="{EMAIL}">
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <div class="col bar">
    <a class="brand" href="{home}">{MARK}<span>Pranav H Nair</span></a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    <div class="tools">
      <button type="button" class="kbd" id="cmdk-open" aria-haspopup="dialog" aria-keyshortcuts="Control+K Meta+K" hidden>Ctrl K</button>
      <button type="button" class="icon-btn" id="theme" aria-label="Switch theme" hidden>{SUN_MOON}</button>
    </div>
  </div>
</header>
<main id="main" class="col">
{body.replace("{up}", up).replace("{home}", home)}
</main>
<footer class="col foot">
  <div class="foot-grid">
    <div class="foot-id">{MARK}<p><b>Pranav H Nair</b><br>Computer science at IIT Jodhpur. Backend systems and security.</p></div>
    <nav aria-label="Work and writing"><h2>Work</h2><a href="{up}projects/">All projects</a><a href="{up}writing/">Writing</a></nav>
    <nav aria-label="Email security"><h2>Email security</h2><a href="{up}security/#check">Check a domain</a><a href="{up}security/sample/">Sample report</a><a href="{up}security/#price">Pricing</a></nav>
    <nav aria-label="Elsewhere"><h2>Elsewhere</h2><a href="{GITHUB}">GitHub</a><a href="{LINKEDIN}">LinkedIn</a><a href="mailto:{EMAIL}">Email</a></nav>
  </div>
  <div class="foot-base"><span>© 2026 Pranav H Nair</span><a href="{REPO}">Site source</a></div>
</footer>
{cmdk(up)}
</body>
</html>
"""
    write(ROOT / route_file(route), html)


# ---------------------------------------------------------------- PROJECT LIST
# (title, page or None, description, stack, links). Dates live on the case-study pages.
PROJECTS = [
    ("EPIC, IT ticketing for EPL Limited", "projects/epic/",
     "EPL's staff raise IT requests in the browser or Microsoft Teams. I designed, built and deployed it alone during my internship, then reviewed it the way an attacker would and hardened it.",
     "FastAPI, React, SQL Server, Entra ID", [("case study", "projects/epic/")], "epic"),
    ("Buffer management and indexing for toyDB", "projects/toydb/",
     "A buffer manager, slotted pages and B+ tree bulk loading for a teaching database. The bulk loader builds the index in 73 page writes, where inserting key by key makes 18,030 page updates.",
     "C", [("case study", "projects/toydb/"), ("source", "https://github.com/pranav-codee/toydb-storage-engine")], "toydb"),
    ("MOD-U-GO, an online exam platform", "projects/mod-u-go/",
     "Proctored exams in the browser, built by a team of four. I wrote classrooms, the grading flow, exam auto-locking and the access rules on student data.",
     "Node.js, React, MongoDB, Redis", [("case study", "projects/mod-u-go/"), ("source", "https://github.com/pranav-codee/mod-u-go")], "modugo"),
    ("Order book simulator", None,
     "A C++ limit order book with price-time priority, built by a team of four. I wrote the matching engine, fixed a rotation bug that crashed it, and halved run time on a one-million-order workload.",
     "C++", [("source", "https://github.com/Abhinav-Kumar2/orderbook-simulator")], None),
    ("BunkCheck", None,
     "A Flutter app for tracking attendance per course, with warnings before attendance drops below the required level, charts, exam dates and CSV export.",
     "Flutter, Dart", [("source", "https://github.com/pranav-codee/attendance2")], None),
    ("KernelKraft", None,
     "An earliest-deadline-first scheduler for the xv6 kernel, with priority donation through pipes, built by a team of three. I wrote the host agent, rewrote the measurement harness, ran and analysed 480 QEMU boots, and fixed a deadline-ordering bug in the scheduler. With donation, a four-stage pipeline on one CPU misses its deadline 1 time in 20 instead of 20 in 20.",
     "C, xv6", [("source", "https://github.com/Ridham1010/kernelkraft")], None),
    ("Email security scanner", None,
     "A Python tool that reads a business's public DNS records, TLS certificate and homepage, and writes a plain-language summary. The domain checker on this site is a small version of it.",
     "Python", [("try the checker", "security/#check")], None),
]


def rows(items, h="h3", thumbs=False):
    """Project rows. With thumbs, a row whose project names a diagram (the sixth field) shows it as a thumbnail."""
    out = []
    for title, href, desc, stack, links, pic in items:
        name = f'<a href="{{up}}{href}">{escape(title)}</a>' if href else escape(title)
        ls = " ".join(f'<a href="{h if h.startswith("http") else "{up}" + h}">{l}</a>' for l, h in links)
        t = f'<div class="row-thumb">{diagrams.thumb(pic, "th-" + pic)}</div>' if thumbs and pic else ""
        out.append(f'<li class="row">{t}<div class="row-head"><{h} class="row-title">{name}</{h}></div>'
                   f'<p>{escape(desc)}</p><div class="row-foot"><span class="mono">{escape(stack)}</span>'
                   f'<span class="row-links">{ls}</span></div></li>')
    return f'<ul class="rows{" thumbs" if thumbs else ""}">' + "".join(out) + "</ul>"


# ---------------------------------------------------------------- BUFFER CHART
# Values from results/buffer_summary.csv in the toyDB repo. Colours are CSS classes,
# validated separately for the light and dark surfaces.
BUFFER = [("Uniform", 9.99, 9.67), ("Hot and cold", 30.70, 12.43), ("Sequential scan", 0.00, 9.00)]


def buffer_chart():
    C, N = ["lru", "mru"], ["LRU", "MRU"]
    x0, y0, h, mx, gw, bw, gap = 44, 196, 170, 35, 158, 44, 2
    out = []
    for v in (0, 10, 20, 30):
        y = num(y0 - v / mx * h)
        out.append(f'<line x1="{x0}" x2="512" y1="{y}" y2="{y}" class="{"grid" if v else "base"}"/>')
        out.append(f'<text x="{x0 - 8}" y="{num(y0 - v / mx * h + 4)}" text-anchor="end" font-size="11" class="t-mut">{v}%</text>')
    for gi, (label, a, b) in enumerate(BUFFER):
        gx = x0 + 24 + gi * gw
        for k, v in enumerate((a, b)):
            bh, x = v / mx * h, gx + k * (bw + gap)
            y = y0 - bh
            if bh > 4:
                d = f"M{x} {y0}V{num(y + 4)}Q{x} {num(y)} {x + 4} {num(y)}H{x + bw - 4}Q{x + bw} {num(y)} {x + bw} {num(y + 4)}V{y0}Z"
            else:  # a zero value still gets a visible 2px stub on the baseline
                d = f"M{x} {y0 - 2}H{x + bw}V{y0}H{x}Z"
            out.append(f'<path class="bar {C[k]}" d="{d}"><title>{label}, {N[k]}: {v:.1f}% hit ratio</title></path>')
            out.append(f'<text x="{num(x + bw / 2)}" y="{num(y - 7)}" text-anchor="middle" font-size="11.5" font-weight="600" class="t-ink">{v:.1f}%</text>')
        out.append(f'<text x="{num(gx + bw + gap / 2)}" y="{y0 + 22}" text-anchor="middle" font-size="12" class="t-mut">{label}</text>')
    return "\n        ".join(out)


BUFFER_TITLE = ("Buffer hit ratio by access pattern. Uniform: LRU 10.0 percent, MRU 9.7 percent. Hot and cold: LRU 30.7 percent, "
                "MRU 12.4 percent. Sequential scan: LRU 0 percent, MRU 9.0 percent.")


def buffer_chart_tall():
    """The same figures as buffer_chart(), as horizontal bars for phones. Each pattern is a label with its
    LRU and MRU bars beneath, values at the bar ends. Labels are 13.5 units, about 10.4 px at 320 px."""
    C, N = ["lru", "mru"], ["LRU", "MRU"]
    x0, mx, pw, bh, gap, top, step = 14, 35, 230, 24, 2, 8, 86
    X = lambda v: x0 + v / mx * pw
    bottom = top + step * len(BUFFER) - 10
    out = []
    for v in (10, 20, 30):  # gridlines only behind the bars, so none runs through a label
        for gi in range(len(BUFFER)):
            gy = top + gi * step
            out.append(f'<line x1="{num(X(v))}" x2="{num(X(v))}" y1="{gy + 18}" y2="{gy + 22 + 2 * bh + gap + 4}" class="grid"/>')
    out.append(f'<line x1="{x0}" x2="{x0}" y1="{top + 18}" y2="{bottom}" class="base"/>')
    for v in (0, 10, 20, 30):
        out.append(f'<text x="{num(X(v))}" y="{bottom + 20}" text-anchor="middle" font-size="13.5" class="t-mut">{v}%</text>')
    for gi, (label, a, b) in enumerate(BUFFER):
        gy = top + gi * step
        out.append(f'<text x="{x0 + 6}" y="{gy + 14}" font-size="13.5" class="t-mut">{label}</text>')
        for k, v in enumerate((a, b)):
            y, w = gy + 22 + k * (bh + gap), X(v) - x0
            if w > 4:
                d = (f"M{x0} {y}H{num(x0 + w - 4)}Q{num(x0 + w)} {y} {num(x0 + w)} {y + 4}V{y + bh - 4}"
                     f"Q{num(x0 + w)} {y + bh} {num(x0 + w - 4)} {y + bh}H{x0}Z")
            else:  # a zero value still gets a visible 2-unit stub on the axis
                d = f"M{x0} {y}H{x0 + 2}V{y + bh}H{x0}Z"
                w = 2
            out.append(f'<path class="bar {C[k]}" d="{d}"><title>{label}, {N[k]}: {v:.1f}% hit ratio</title></path>')
            out.append(f'<text x="{num(x0 + w + 6)}" y="{num(y + bh / 2 + 5)}" font-size="13.5" font-weight="600" class="t-ink">{v:.1f}%</text>')
    return "\n        ".join(out)


# Booking, present only when CALCOM is set: links to the calendar on the contact page, and the calendar.
BOOK_LINK = '<a href="{up}contact/#book">Book a call</a>' if CAL_URL else ""
# The inline calendar. Its height is set per breakpoint in site.css, so the space is reserved before
# the frame loads. The plain link is the fallback if the frame is blocked.
BOOK_SECTION = f"""
<section class="sec" aria-labelledby="book">
  <div class="lead-row">{lead("Book a call", "h2", "book")}<a class="lead-link" href="{CAL_URL}">Open the booking page</a></div>
  <div class="cal-frame"><iframe src="{escape(CAL_FRAME or "")}" title="Book a call with Pranav H Nair: choose a date and time" loading="lazy" data-cal sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox"></iframe></div>
</section>
""" if CAL_URL else ""


# ---------------------------------------------------------------- HOME
HOME = f"""
<section class="intro">
  <div class="id"><h1>Pranav H Nair</h1><p class="sub">Computer science at IIT Jodhpur. Backend systems and security.</p></div>
  <p>I build backend systems and the security around them.</p>
  <p class="soft">I'm open to summer 2027 internships, and to remote part-time work during the semester.</p>
  <p class="status mono"><span class="dot" aria-hidden="true"></span>open to internships<span class="clock" id="clock" hidden>India <b id="clock-time"></b> <span id="clock-rel"></span></span></p>
  <p class="links"><a href="{GITHUB}">GitHub</a><a href="{LINKEDIN}">LinkedIn</a><a href="mailto:{EMAIL}">{EMAIL}</a></p>
</section>

<section class="sec">
  {lead("Work")}
  {rows(PROJECTS[:3], thumbs=True)}
  <p class="more"><a href="{{up}}projects/">all {len(PROJECTS)} projects</a></p>
</section>

<section class="sec">
  {lead("Record")}
  <dl class="record">
    <dt>Degree</dt><dd>B.Tech, Computer Science and Engineering, IIT Jodhpur, 2024 to 2028</dd>
    <dt>Internship</dt><dd>Software development and cybersecurity intern, EPL Limited, Mumbai, May to July 2026</dd>
    <dt>Research</dt><dd>Undergraduate researcher, SPriT Lab, IIT Jodhpur</dd>
    <dt>Codeforces</dt><dd>Expert, rated 1727</dd>
    <dt>JEE Advanced</dt><dd>All India Rank 2674, 2024</dd>
    <dt>Stack</dt><dd>Python, C++, C, JavaScript, FastAPI, Node.js, React, SQL Server, MongoDB, Redis, Linux, Nginx, pytest, Locust</dd>
  </dl>
</section>

<section class="sec">
  {lead("Writing")}
  <!--POSTS-->
  <p class="more"><a href="{{up}}writing/">all writing</a></p>
</section>

<section class="sec">
  {lead("Email security")}
  <p>Missing or broken SPF, DKIM and DMARC records send a business's invoices to spam and let anyone send email in its name. I set them up for a flat ₹2,999, and you pay after the checks pass.</p>
  <p class="links"><a href="{{up}}security/#check">check your domain</a><a href="{{up}}security/">how it works</a><a href="{{up}}security/sample/">see a sample report</a></p>
</section>

<section class="sec">
  {lead("Contact")}
  <p>Internships, freelance work, or a look at your email setup. Write to me, and I usually reply within a day.</p>
  <p class="links"><a href="mailto:{EMAIL}">{EMAIL}</a><a href="{LINKEDIN}">LinkedIn</a><a href="{GITHUB}">GitHub</a></p>
</section>
"""

# ---------------------------------------------------------------- PROJECTS PAGE
PROJECTS_PAGE = f"""
<header class="case-head">
  <h1>Work</h1>
  <p class="sub">Projects I built or led. On team projects, the part I wrote is marked.</p>
</header>

<section class="sec" aria-label="Projects">
  {rows(PROJECTS, "h2")}
</section>

<section class="sec">
  {lead("Research, in progress")}
  <p>At SPriT Lab, IIT Jodhpur, under Dr. Susil Kumar Mohanty, I'm designing a verifiable retrieval scheme for hospitals that answer questions from private records. Each hospital commits to its documents with a Merkle tree, and zero-knowledge proofs show that the documents it retrieved are the right ones without revealing them. The work started in August 2026 and is at the design stage.</p>
</section>
"""


def pager(prev, nxt):
    a = (f'<a href="{{up}}projects/{prev[0]}"><span class="mono">previous</span>{prev[1]}</a>' if prev
         else '<a href="{up}projects/"><span class="mono">back to</span>All projects</a>')
    b = (f'<a class="next" href="{{up}}projects/{nxt[0]}"><span class="mono">next</span>{nxt[1]}</a>' if nxt
         else '<a class="next" href="{up}projects/"><span class="mono">back to</span>All projects</a>')
    return f'<nav class="pager" aria-label="More projects">{a}{b}</nav>'


def case_head(title, sub, meta):
    m = "".join(f"<span>{x}</span>" for x in meta)
    return (f'<header class="case-head"><p class="crumb mono"><a href="{{up}}projects/">work</a> /</p>'
            f'<h1>{title}</h1><p class="sub">{sub}</p><p class="meta mono">{m}</p></header>')


# ---------------------------------------------------------------- EPIC
EPIC = case_head("EPIC", "An IT ticketing platform for EPL Limited's staff, built during my internship.",
                 ["May to July 2026", "built alone", "FastAPI, React, Microsoft SQL Server"]) + """
<section class="sec">
  <p>EPL's staff raise IT requests through EPIC, in the browser or inside Microsoft Teams, and sign in with their Microsoft accounts. It is sized for about 2,300 staff, and as of November 2026 head-office employees are piloting it. I designed and wrote the backend, the frontend and the Teams package, deployed it on the company's own servers, and wrote setup guides for Windows Server and Ubuntu.</p>
  <dl class="record">
    <dt>Workflow</dt><dd>Tickets follow a state machine specific to their type, and every change goes into an insert-only audit log.</dd>
    <dt>Deadlines</dt><dd>An SLA engine counts only business hours, Monday to Saturday, 9 to 6 IST. An escalation scanner, which recovers after a crash, raises tickets that breach.</dd>
    <dt>Reliability</dt><dd>Ticket numbers come from a single atomic SQL update, so simultaneous requests can't collide, and failed Teams notifications go to a retry queue.</dd>
    <dt>Reporting</dt><dd>Dashboards for daily operations, SLA compliance by priority and ticket ageing, with Excel and PDF export.</dd>
    <dt>Evidence</dt><dd>103 automated tests. Locust load tests at 40 concurrent users ran with no errors and a p95 response under one second, and showed SQLite's single-writer limit, which settled Microsoft SQL Server as the production database.</dd>
  </dl>
</section>

<section class="sec">
  <h2 class="lead">Architecture</h2>
  <figure class="fig">
    <svg class="diagram v-wide" viewBox="0 0 440 404" width="440" height="404" role="img" aria-labelledby="arch-t">
      <title id="arch-t">EPIC's architecture. Staff use a React web app or Microsoft Teams and sign in through Microsoft Entra ID. Requests pass through Nginx to a FastAPI service on Gunicorn with role checks, an SLA engine and an insert-only audit log, which stores data in Microsoft SQL Server on EPL's own servers.</title>
      <defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="d-arrowhead"/></marker></defs>
      <rect x="20" y="20" width="180" height="56" class="d-box"/>
      <text x="110" y="44" text-anchor="middle" font-size="14" font-weight="700" class="t-ink">Staff</text>
      <text x="110" y="63" text-anchor="middle" font-size="12" class="t-mut">React web app, Teams</text>
      <rect x="240" y="20" width="180" height="56" class="d-box"/>
      <text x="330" y="44" text-anchor="middle" font-size="14" font-weight="700" class="t-ink">Microsoft Entra ID</text>
      <text x="330" y="63" text-anchor="middle" font-size="12" class="t-mut">Sign-in over OIDC</text>
      <path d="M200 48H236" class="d-line" marker-end="url(#ah)" marker-start="url(#ah)"/>
      <path d="M110 76V112" class="d-line" marker-end="url(#ah)"/>
      <rect x="20" y="116" width="400" height="44" class="d-solid"/>
      <text x="38" y="143" font-size="13" font-weight="700" class="t-on">Nginx</text>
      <text x="88" y="143" font-size="12" class="t-on-mut">TLS termination, reverse proxy</text>
      <path d="M220 160V190" class="d-line" marker-end="url(#ah)"/>
      <rect x="20" y="194" width="400" height="118" class="d-frame"/>
      <text x="38" y="220" font-size="14" font-weight="700" class="t-ink">FastAPI on Gunicorn</text>
      <text x="402" y="220" text-anchor="end" font-size="12" class="t-mut">JWT sessions</text>
      <rect x="36" y="234" width="116" height="62" class="d-cell"/>
      <text x="94" y="261" text-anchor="middle" font-size="12" font-weight="700" class="t-ink">Role checks</text>
      <text x="94" y="279" text-anchor="middle" font-size="11" class="t-mut">4 roles</text>
      <rect x="162" y="234" width="116" height="62" class="d-cell"/>
      <text x="220" y="261" text-anchor="middle" font-size="12" font-weight="700" class="t-ink">SLA engine</text>
      <text x="220" y="279" text-anchor="middle" font-size="11" class="t-mut">business hours</text>
      <rect x="288" y="234" width="116" height="62" class="d-accent"/>
      <text x="346" y="261" text-anchor="middle" font-size="12" font-weight="700" class="t-ink">Audit log</text>
      <text x="346" y="279" text-anchor="middle" font-size="11" class="t-mut">insert-only</text>
      <path d="M220 312V340" class="d-line" marker-end="url(#ah)"/>
      <path d="M100 352V384A120 11 0 0 0 340 384V352" class="d-box"/>
      <ellipse cx="220" cy="352" rx="120" ry="11" class="d-cell"/>
      <text x="220" y="381" text-anchor="middle" font-size="12.5" font-weight="700" class="t-ink">Microsoft SQL Server, on-premises</text>
    </svg>
    <svg class="diagram v-tall" viewBox="0 0 300 510" width="300" height="510" role="img" aria-labelledby="arch-tall-t">
      <title id="arch-tall-t">EPIC's architecture. Staff use a React web app or Microsoft Teams and sign in through Microsoft Entra ID. Requests pass through Nginx to a FastAPI service on Gunicorn with role checks, an SLA engine and an insert-only audit log, which stores data in Microsoft SQL Server on EPL's own servers.</title>
      <defs><marker id="arch-tall-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="d-arrowhead"/></marker></defs>
      <rect x="8" y="8" width="126" height="84" class="d-box"/>
      <text x="71" y="38" text-anchor="middle" font-size="15.5" font-weight="700" class="t-ink">Staff</text>
      <text x="71" y="60" text-anchor="middle" font-size="13.5" class="t-mut">React web app,</text>
      <text x="71" y="78" text-anchor="middle" font-size="13.5" class="t-mut">Teams</text>
      <rect x="166" y="8" width="126" height="84" class="d-box"/>
      <text x="229" y="32" text-anchor="middle" font-size="15.5" font-weight="700" class="t-ink">Microsoft</text>
      <text x="229" y="51" text-anchor="middle" font-size="15.5" font-weight="700" class="t-ink">Entra ID</text>
      <text x="229" y="76" text-anchor="middle" font-size="13.5" class="t-mut">Sign-in over OIDC</text>
      <path d="M136 50H164" class="d-line" marker-end="url(#arch-tall-ah)" marker-start="url(#arch-tall-ah)"/>
      <path d="M71 92V120" class="d-line" marker-end="url(#arch-tall-ah)"/>
      <rect x="8" y="124" width="284" height="56" class="d-solid"/>
      <text x="22" y="148" font-size="15.5" font-weight="700" class="t-on">Nginx</text>
      <text x="22" y="168" font-size="13.5" class="t-on-mut">TLS termination, reverse proxy</text>
      <path d="M150 180V206" class="d-line" marker-end="url(#arch-tall-ah)"/>
      <rect x="8" y="210" width="284" height="192" class="d-frame"/>
      <text x="22" y="236" font-size="15.5" font-weight="700" class="t-ink">FastAPI on Gunicorn</text>
      <text x="22" y="256" font-size="13.5" class="t-mut">JWT sessions</text>
      <rect x="22" y="268" width="256" height="36" class="d-cell"/>
      <text x="34" y="291" font-size="13.5" font-weight="700" class="t-ink">Role checks</text>
      <text x="266" y="291" text-anchor="end" font-size="13.5" class="t-mut">4 roles</text>
      <rect x="22" y="312" width="256" height="36" class="d-cell"/>
      <text x="34" y="335" font-size="13.5" font-weight="700" class="t-ink">SLA engine</text>
      <text x="266" y="335" text-anchor="end" font-size="13.5" class="t-mut">business hours</text>
      <rect x="22" y="356" width="256" height="36" class="d-accent"/>
      <text x="34" y="379" font-size="13.5" font-weight="700" class="t-ink">Audit log</text>
      <text x="266" y="379" text-anchor="end" font-size="13.5" class="t-mut">insert-only</text>
      <path d="M150 402V428" class="d-line" marker-end="url(#arch-tall-ah)"/>
      <path d="M30 442V488A120 11 0 0 0 270 488V442" class="d-box"/>
      <ellipse cx="150" cy="442" rx="120" ry="11" class="d-cell"/>
      <text x="150" y="472" text-anchor="middle" font-size="13.5" font-weight="700" class="t-ink">Microsoft SQL Server,</text>
      <text x="150" y="490" text-anchor="middle" font-size="13.5" font-weight="700" class="t-ink">on-premises</text>
    </svg>
    <figcaption>A request's path from sign-in to the database.</figcaption>
  </figure>
</section>

<section class="sec">
  <h2 class="lead">Security controls</h2>
  <p>After the features were in, I reviewed EPIC the way an attacker would and hardened it. Every control below has regression tests.</p>
  <dl class="record">
    <dt>Sign-in</dt><dd>Microsoft Entra ID over OIDC, with the OAuth state bound to the user's session.</dd>
    <dt>Authentication</dt><dd>Fails closed. If the identity provider can't be reached or answers unexpectedly, the request is refused.</dd>
    <dt>Sessions</dt><dd>Revocable on the server, so signing out or disabling an account takes effect at once.</dd>
    <dt>Access</dt><dd>Four roles, with ownership checks on every ticket read and write.</dd>
    <dt>Forged requests</dt><dd>CSRF tokens on every state-changing request.</dd>
    <dt>Rate limiting</dt><dd>Limits keyed to the real client address, so forged forwarding headers can't get around them.</dd>
    <dt>Cross-origin</dt><dd>A strict CORS allow-list and security headers on every response.</dd>
    <dt>Uploads</dt><dd>Type and size validation on every attachment.</dd>
    <dt>Concurrency</dt><dd>Atomic ticket numbering and row locking.</dd>
  </dl>
</section>
""" + pager(None, ("toydb/", "toyDB buffer management and indexing"))

# ---------------------------------------------------------------- toyDB
TOYDB = case_head("Buffer management and indexing for toyDB", "Three additions to a teaching database, each measured against what it replaces.",
                  ["November 2026", "with Ridham Shah", "C", '<a href="https://github.com/pranav-codee/toydb-storage-engine">source</a>']) + """
<section class="sec">
  <p>toyDB has a paged-file layer and a B+ tree layer. We added three things to it, for the database systems course.</p>
  <dl class="record">
    <dt>Buffer manager</dt><dd>A configurable pool with LRU or MRU replacement chosen per file, dirty-page tracking, and eight I/O counters per file. A randomized stress test checks it against an independent model across 20 seeds.</dd>
    <dt>Slotted pages</dt><dd>A heap file of variable-length records, compared with fixed-length pages on the 17,813-record student table.</dd>
    <dt>Bulk loading</dt><dd>A loader that builds the B+ tree bottom-up from sorted keys, compared with inserting keys one at a time.</dd>
  </dl>
  <p class="soft">Every change to the provided code is marked in the source, and each design decision is written down with its reason.</p>
</section>

<section class="sec">
  <h2 class="lead">Buffer hit ratio</h2>
  <figure class="fig">
    <div class="legend" aria-hidden="true"><span class="k-lru">LRU</span><span class="k-mru">MRU</span></div>
    <svg class="chart v-wide" viewBox="0 0 520 240" role="img" aria-labelledby="bc-t"><title id="bc-t"><!--BC-TITLE--></title>
        <!--CHART-->
    </svg>
    <svg class="chart v-tall" viewBox="0 0 300 284" width="300" height="284" role="img" aria-labelledby="bc-tt"><title id="bc-tt"><!--BC-TITLE--></title>
        <!--CHART-TALL-->
    </svg>
    <figcaption>A 100-frame pool over a 1,000-page file, half reads and half writes. LRU wins when a small set of pages is hot. On repeated sequential scans larger than the pool, LRU evicts each page just before it is needed again, and MRU keeps some.</figcaption>
  </figure>
</section>

<section class="sec">
  <h2 class="lead">Building the index three ways</h2>
  <p>Same 17,813 roll-number keys, same 50-frame pool. Bulk loading packs leaves almost full, so the index is a third smaller, and it writes each page about once.</p>
  <section class="tbl-scroll" tabindex="0" aria-label="Index build results">
    <table class="tbl">
      <thead><tr><th scope="col">Method</th><th scope="col" class="num">Index pages</th><th scope="col" class="num">Leaf fill</th><th scope="col" class="num">Build time</th><th scope="col" class="num">Index time</th><th scope="col" class="num">Page writes</th></tr></thead>
      <tbody>
        <tr><td>Insert keys from the finished heap file</td><td class="num">110</td><td class="num">64.3%</td><td class="num">8.4 ms</td><td class="num">4.3 ms</td><td class="num">140</td></tr>
        <tr><td>Insert keys while loading the heap file</td><td class="num">110</td><td class="num">64.3%</td><td class="num">2,001.9 ms</td><td class="num">23.2 ms</td><td class="num">16,168</td></tr>
        <tr class="best"><td>Bulk load sorted keys (new)</td><td class="num">72</td><td class="num">98.8%</td><td class="num">6.6 ms</td><td class="num">1.3 ms</td><td class="num">73</td></tr>
      </tbody>
    </table>
  </section>
  <p class="soft">The second method's build time includes loading the heap file through the same buffer pool. Times are means of five runs.</p>
</section>

<section class="sec">
  <h2 class="lead">Slotted pages against fixed slots</h2>
  <p>Slotted pages stored all 17,813 records at 95.0% space utilization. Fixed 100-byte slots reached 95.7% only by cutting 5,749 records short, and the smallest fixed size that cut none, 110 bytes, fell to 86.8%.</p>
</section>
""".replace("<!--CHART-->", buffer_chart()).replace("<!--CHART-TALL-->", buffer_chart_tall()).replace(
    "<!--BC-TITLE-->", BUFFER_TITLE) + pager(("epic/", "EPIC"), ("mod-u-go/", "MOD-U-GO"))

# ---------------------------------------------------------------- MOD-U-GO
MUG = case_head("MOD-U-GO", "An online exam platform. Teachers create exams, students take them in the browser, and the platform watches for cheating while it grades.",
                ["February to April 2026", "team of four, with Shrey Shah, Atharv Dhuvad and Ridham Shah", "Node.js, React, MongoDB, Redis",
                 '<a href="https://github.com/pranav-codee/mod-u-go">source</a>']) + """
<section class="sec">
  <h2 class="lead">What I built</h2>
  <dl class="record">
    <dt>Auto-locking</dt><dd>A submission locks once a student passes the violation limit, and the teacher can review it, unlock it and notify the student.</dd>
    <dt>Classrooms</dt><dd>Grouping exams by teacher, with role and ownership checks so students see only their own results.</dd>
    <dt>Student APIs</dt><dd>Answers and explanations stay hidden until the teacher releases results, and proctoring events, webcam snapshots and scores never reach the student.</dd>
    <dt>Grading</dt><dd>Manual score overrides checked against each question's maximum marks, and a rebuilt grading dashboard in React.</dd>
  </dl>
</section>

<section class="sec">
  <h2 class="lead">What the team built</h2>
  <ul class="plain">
    <li>Gaze tracking with WebGazer.js that flags a violation only after the student looks away for five unbroken seconds, so brief glances don't count.</li>
    <li>A rolling video buffer of overlapping recorders, so each violation is saved as one clean 10-second clip that starts about 4.5 seconds before it.</li>
    <li>Semantic grading of written answers with a small language model, run through a Bull and Redis queue with retries, falling back to direct grading when Redis is down.</li>
    <li>Focus-loss tracking, blocked copy and screenshot shortcuts, and lockouts after repeated failed logins.</li>
  </ul>
</section>
""" + pager(("toydb/", "toyDB buffer management and indexing"), None)

# ---------------------------------------------------------------- SECURITY
SECURITY = f"""
<header class="case-head">
  <h1>Email security for small businesses</h1>
  <p class="sub">SPF, DKIM and DMARC are three public settings that help mail providers tell your email from forgeries. Without them, invoices land in spam more often, and forging your address is easier.</p>
</header>

<section class="sec" aria-labelledby="check">
  <h2 class="lead" id="check">Check your domain</h2>
  <form class="checker" id="checker" novalidate hidden>
    <label for="domain">Your domain or work email address</label>
    <div class="field-row">
      <input id="domain" type="text" inputmode="url" maxlength="300" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="yourbusiness.com" aria-describedby="domain-hint">
      <button class="btn" type="submit" id="go">Check</button>
    </div>
    <p class="hint" id="domain-hint">Lookups go from your browser to public DNS services run by Google and Cloudflare. Nothing is sent to me.</p>
    <div class="result" id="result" hidden></div>
  </form>
  <noscript><p>The checker runs in your browser and needs JavaScript. Without it, write to <a href="{ENQUIRY_HREF}">{EMAIL}</a> with your domain and I'll send the same summary.</p></noscript>
</section>

<section class="sec">
  {lead("How they protect you")}
  {diagrams.checkpoints("sec-cp")}
</section>

<section class="sec">
  {lead("How it works")}
  <ol class="timeline">
    <li>{diagrams.icon_svg("check")}<p><b>I check</b> your domain's public records.</p></li>
    <li>{diagrams.icon_svg("summary")}<p><b>You read</b> a free one-page summary.</p></li>
    <li>{diagrams.icon_svg("screen")}<p><b>We fix it</b> on a screen-share, with you logged in.</p></li>
    <li>{diagrams.icon_svg("rupee")}<p><b>You pay</b> once SPF and DKIM pass and DMARC is live.</p></li>
    <li>{diagrams.icon_svg("enforce")}<p><b>I enforce DMARC</b> once every service passes.</p></li>
  </ol>
</section>

<section class="sec" aria-labelledby="price">
  <h2 class="lead" id="price">Price</h2>
  <div class="price">
    <p class="amt">₹2,999 <span class="mono">one domain, flat fee</span></p>
    <ul class="plain">
      <li>SPF, DKIM and DMARC, set up for your provider</li>
      <li>Every service that sends as you, covered</li>
      <li>Switching DMARC to enforcement about three weeks later</li>
      <li>A short before-and-after report</li>
    </ul>
    <p>You pay after the setup call, once SPF and DKIM pass and DMARC is live, by UPI or bank transfer, and you get an invoice. Several domains or many sending services are quoted first.</p>
    <p class="cta"><a class="btn" href="{ENQUIRY_HREF}" data-enquiry>Ask about your domain</a>{BOOK_LINK}<a href="{{up}}security/sample/">See a sample report</a></p>
    {WEBMAIL}
  </div>
  <!--PREVIEW-->
</section>

<section class="sec">
  {lead("Who does the work")}
  <p>I do: Pranav H Nair, a computer science student at IIT Jodhpur. As an intern at EPL Limited I built the IT ticketing platform and <a href="{{up}}projects/epic/">its security controls</a>. I usually reply within a day.</p>
</section>

<section class="sec" aria-labelledby="questions">
  <h2 class="lead" id="questions">Questions</h2>
  <div class="faq">
    <details><summary>Will this stop my email from working?</summary><p>No. DMARC starts in monitoring mode, blocking nothing. I switch on blocking about three weeks later, once every service passes, as part of the fee.</p></details>
    <details><summary>What if a change causes a problem?</summary><p>I note each record's old value first, so any step can be undone in minutes.</p></details>
    <details><summary>Do you need my passwords?</summary><p>No. You stay logged in and approve each change on a screen-share. I never ask for or keep one.</p></details>
    <details><summary>How long does it take?</summary><p>About an hour on a call per domain. A new DKIM key can take longer to show everywhere.</p></details>
    <details><summary>Do you test my website or systems?</summary><p>Not without your written permission. Until then I read only public records, as any mail server does.</p></details>
    <details><summary>Can my team do it themselves?</summary><p>Yes. The free summary says exactly what to change.</p></details>
    <details><summary>What can the checker miss?</summary><p>DKIM keys under a custom selector, and SPF's ten-lookup limit. The free summary covers both.</p></details>
  </div>
</section>
"""

# ---------------------------------------------------------------- CONTACT
CONTACT = f"""
<header class="case-head">
  <h1>Contact</h1>
  <p class="sub">Internships, freelance work, or a look at your business's email setup. Write to me, and I usually reply within a day.</p>
</header>
{BOOK_SECTION}
<section class="sec" aria-labelledby="write">
  {lead("Or write" if CAL_URL else "Write", "h2", "write")}
  <p class="bigmail"><a href="mailto:{EMAIL}">{EMAIL}</a></p>
  <p class="copy-line" hidden><button type="button" class="kbd" data-copy="{EMAIL}">copy address</button> <span class="copied mono" role="status"></span></p>
  <p class="links"><a href="{LINKEDIN}">LinkedIn</a><a href="{GITHUB}">GitHub</a></p>
</section>

<section class="sec">
  {lead("Details")}
  <dl class="record">
    <dt>Looking for</dt><dd>Summer 2027 internships, and remote part-time work during the semester</dd>
    <dt>Based in</dt><dd>Mumbai and Jodhpur, India</dd>
    <dt>Studying at</dt><dd>IIT Jodhpur</dd>
  </dl>
</section>
"""

# ---------------------------------------------------------------- 404
NOT_FOUND = f"""
<section class="sec first">
  {lead("Page not found", "h1")}
  <p>Nothing lives at this address. It may have moved when the site was reorganised.</p>
  <p class="links"><a href="{{home}}">home</a><a href="{{up}}projects/">work</a><a href="{{up}}writing/">writing</a><a href="{{up}}contact/">contact</a></p>
</section>
"""

# ---------------------------------------------------------------- WRITING
# Posts are Markdown files in content/writing/ with a small front matter block:
#   ---
#   title: ...
#   slug: ...
#   date: YYYY-MM-DD
#   description: ...
#   ---
WORDS_PER_MINUTE = 220


def heading_id(value, separator):
    """Heading ids for linking. A leading number ("1. Two SPF records") is dropped, since ids must start with a letter."""
    from markdown.extensions.toc import slugify
    slug = re.sub(r"^[\d-]+", "", slugify(value, separator))
    return slug or "section"


def load_posts():
    # Drafts live in content/drafts/, which .gitignore keeps out of the repository: the repository is
    # public and GitHub Pages serves every committed file, so a draft in content/writing/ would be
    # readable by anyone. The build refuses a draft there, and refuses a non-draft in content/drafts/.
    posts = []
    files = [(f, False) for f in sorted((ROOT / "content" / "writing").glob("*.md"))]
    files += [(f, True) for f in sorted((ROOT / "content" / "drafts").glob("*.md"))]
    for f, in_drafts in files:
        raw = f.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
        if not m:
            raise SystemExit(f"{f.name}: missing front matter")
        meta = dict(line.split(": ", 1) for line in m.group(1).splitlines() if line.strip())
        for k in ("title", "slug", "date", "description"):
            if not meta.get(k):
                raise SystemExit(f"{f.name}: front matter needs {k}")
        if not re.fullmatch(r"[a-z0-9-]+", meta["slug"]):
            raise SystemExit(f"{f.name}: slug may use only a-z, 0-9 and hyphens")
        draft = meta.get("draft", "false")
        if draft not in ("true", "false"):
            raise SystemExit(f"{f.name}: draft must be true or false")
        if draft == "true" and not in_drafts:
            raise SystemExit(f"{f.name}: is a draft, so move it to content/drafts/; everything in content/writing/ is public on GitHub")
        if draft == "false" and in_drafts:
            raise SystemExit(f"{f.name}: to publish it, move it to content/writing/; content/drafts/ is never committed")
        if draft == "true":
            # A draft is never built, listed, put in the feed, the sitemap or the Ctrl K menu.
            # If it was published before, remove the old page so it can't linger.
            # (and the redirect stub at its old .html address).
            built = ROOT / "writing" / meta["slug"]
            (built / "index.html").unlink(missing_ok=True)
            if built.is_dir() and not any(built.iterdir()):
                built.rmdir()
            (ROOT / "writing" / f"{meta['slug']}.html").unlink(missing_ok=True)
            continue
        text = m.group(2)
        md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "toc"], output_format="html",
                               extension_configs={"toc": {"slugify": heading_id}})
        html = md.convert(text)
        # Wide tables and code scroll sideways on a phone, so keyboard users must be able to focus them.
        html = re.sub(r"<table>.*?</table>", lambda m: '<section class="tbl-scroll" tabindex="0" aria-label="Table">' + m.group(0) + "</section>", html, flags=re.S)
        html = html.replace("<pre>", '<pre tabindex="0">')
        html = diagrams.expand(html, meta["slug"])  # <!-- diagram: name --> lines become figures
        prose = re.sub(r"\]\([^)]*\)", "]", re.sub(r"<!--.*?-->", "", text, flags=re.S))  # link targets and comments aren't read
        words = len(re.findall(r"[A-Za-z0-9][^\s]*", prose))
        posts.append({"title": meta["title"], "slug": meta["slug"], "date": date.fromisoformat(meta["date"]),
                      "description": meta["description"], "html": html, "words": words,
                      "minutes": max(1, math.ceil(words / WORDS_PER_MINUTE))})
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    return posts


POSTS.extend(load_posts())


def post_list(with_desc=False):
    out = []
    for p in POSTS:
        d = f'<p>{escape(p["description"])}</p>' if with_desc else ""
        out.append(f'<li><time class="mono" datetime="{p["date"].isoformat()}">{short_date(p["date"])}</time>'
                   f'<a href="{{up}}writing/{p["slug"]}/">{escape(p["title"])}</a>'
                   f'<span class="mono">{p["minutes"]} min read</span>{d}</li>')
    return '<ul class="posts">' + "".join(out) + "</ul>"


WRITING_INDEX = f"""
<header class="case-head">
  <h1>Writing</h1>
  <p class="sub">Plain-language notes on email security and the systems I build.</p>
</header>

<section class="sec" aria-label="Posts">
  {post_list(with_desc=True)}
  <p class="more"><a href="{{up}}writing/feed.xml">Atom feed</a></p>
</section>
"""


def post_page(p):
    return f"""
<article itemscope itemtype="https://schema.org/BlogPosting">
<header class="case-head">
  <p class="crumb mono"><a href="{{up}}writing/">writing</a> /</p>
  <h1 itemprop="headline">{escape(p["title"])}</h1>
  <p class="sub" itemprop="description">{escape(p["description"])}</p>
  <p class="meta mono"><time datetime="{p["date"].isoformat()}" itemprop="datePublished">{long_date(p["date"])}</time><span>{p["minutes"]} min read</span><span itemprop="author" itemscope itemtype="https://schema.org/Person"><span itemprop="name">{AUTHOR}</span></span></p>
  <link itemprop="mainEntityOfPage" href="{public_url("writing/" + p["slug"] + "/")}">
</header>
<div class="prose sec" itemprop="articleBody">
{p["html"]}
</div>
</article>
<nav class="pager" aria-label="More writing"><a href="{{up}}writing/"><span class="mono">back to</span>All writing</a></nav>
"""


def atom_feed():
    updated = max(p["date"] for p in POSTS).isoformat() + "T00:00:00+05:30"
    entries = []
    for p in POSTS:
        url = public_url(f"writing/{p['slug']}/")
        stamp = p["date"].isoformat() + "T00:00:00+05:30"
        entries.append(f"""  <entry>
    <title>{escape(p["title"])}</title>
    <link href="{url}"/>
    <id>{url}</id>
    <published>{stamp}</published>
    <updated>{stamp}</updated>
    <summary>{escape(p["description"])}</summary>
    <content type="html" xml:base="{url}">{escape(p["html"])}</content>
  </entry>
""")
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en-IN">
  <title>Writing by {AUTHOR}</title>
  <subtitle>Plain-language notes on email security and the systems I build.</subtitle>
  <link href="{SITE}/writing/feed.xml" rel="self"/>
  <link href="{SITE}/writing/"/>
  <id>{SITE}/writing/</id>
  <updated>{updated}</updated>
  <author><name>{AUTHOR}</name><uri>{SITE}/</uri></author>
{"".join(entries)}</feed>
"""


# ---------------------------------------------------------------- SAMPLE REPORT
# Everything on these pages comes from security/sample/data.json, which
# tools/sample_data.py generates. tools/make_sample.py writes the PDF and the
# spreadsheet from the same file, and tests/test_sample.py checks they agree.
SAMPLE_DIR = ROOT / "security" / "sample"
SAMPLE = json.loads((SAMPLE_DIR / "data.json").read_text(encoding="utf-8"))
SAMPLE_FLAG = f'<p class="sample-flag mono">{escape(SAMPLE["label"])}</p>'


def sample_stats():
    h = SAMPLE["headline"]
    items = [(f'Your mail passing DMARC since day {SAMPLE["timeline"]["mailchimp_dkim_day"]}',
              f'{h["legitimate_share_passing_after_fixes"]}%'), ("Messages seen", f'{h["messages_seen"]:,}'),
             ("Forged messages spotted", f'{h["forged_spotted"]:,}'), ("Days monitored", f'{h["days_monitored"]}')]
    return '<dl class="stats">' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in items) + "</dl>"


def file_size(name):
    f = SAMPLE_DIR / name
    return f", {math.ceil(f.stat().st_size / 1024)} KB" if f.exists() else ""


# The dashboard chart in two layouts drawn from the same data: wide from 641 px and in print, and
# tall (a narrower viewBox with larger type) on phones, where the smallest label is 13.5 units, so
# about 10.4 px on a 320 px screen. site.css shows one or the other.
SAMPLE_CHART = {
    "wide": dict(x0=44, x1=548, y0=230, yt=40, fs=11, fe=11.5, dy=4),
    "tall": dict(x0=48, x1=288, y0=252, yt=48, fs=13.5, fe=13.5, dy=5),
}


def sample_chart(layout="wide"):
    days = SAMPLE["days"]
    c = SAMPLE_CHART[layout]
    x0, x1, y0, yt, fs, fe = c["x0"], c["x1"], c["y0"], c["yt"], num(c["fs"]), num(c["fe"])
    n = len(days)
    X = lambda d: x0 + 12 + (d - 1) * (x1 - x0 - 24) / (n - 1)
    Y = lambda v: y0 - v / 100 * (y0 - yt)
    out = []
    for v in (0, 25, 50, 75, 100):
        out.append(f'<line x1="{x0}" x2="{x1}" y1="{num(Y(v))}" y2="{num(Y(v))}" class="{"grid" if v else "base"}"/>')
        out.append(f'<text x="{x0 - 8}" y="{num(Y(v) + c["dy"])}" text-anchor="end" font-size="{fs}" class="t-mut">{v}%</text>')
    for d in (1, 5, 10, 15, n):
        out.append(f'<text x="{num(X(d))}" y="{y0 + 20}" text-anchor="middle" font-size="{fs}" class="t-mut">day {d}</text>')
    e = SAMPLE["timeline"]["enforcement_day"]
    out.append(f'<line x1="{num(X(e))}" x2="{num(X(e))}" y1="{yt - 22}" y2="{y0}" class="enforce"/>')
    out.append(f'<text x="{num(X(e) - 6)}" y="{yt - 14}" text-anchor="end" font-size="{fe}" font-weight="600" class="t-ink">p=quarantine from day {e}</text>')
    pts = " ".join(f"{num(X(d['day']))},{num(Y(d['share_pass']))}" for d in days)
    out.append(f'<polyline points="{pts}" class="series"/>')
    for d in days:
        forged = d["sources"]["unknown"]["messages"]
        tip = (f'Day {d["day"]}, {long_date(date.fromisoformat(d["date"]))}: {d["share_pass"]}% passed '
               f'({d["pass"]} of {d["messages"]} messages, {forged} forged). Policy p={d["policy"]}.')
        x, y = num(X(d["day"])), num(Y(d["share_pass"]))
        out.append(f'<g class="pt"><title>{tip}</title><circle cx="{x}" cy="{y}" r="12" class="hit"/><circle cx="{x}" cy="{y}" r="4" class="dot"/></g>')
    return "\n        ".join(out)


def chart_summary():
    days = SAMPLE["days"]
    low = min(days, key=lambda d: d["share_pass"])
    t = SAMPLE["timeline"]
    return (f"Daily share of mail passing DMARC for {SAMPLE['domain']}, day 1 to day {len(days)}. "
            f"It was {days[0]['share_pass']}% on day 1 and lowest on day {low['day']} at {low['share_pass']}%, "
            f"when the newsletter went out before Mailchimp's DKIM records were live. From day {t['mailchimp_dkim_day']} "
            f"every message the business sent passed, and the only failures were forged messages. "
            f"Enforcement with p=quarantine started on day {t['enforcement_day']}.")


def sample_sources_table():
    rows_ = "".join(f'<tr><td>{escape(s["name"])}</td><td>{escape(s["role"])}</td><td class="num">{s["messages"]:,}</td>'
                    f'<td class="num">{s["pass_rate"]}%</td><td>{escape(s["verdict"])}</td></tr>' for s in SAMPLE["sources"])
    h = SAMPLE["headline"]
    rows_ += (f'<tr class="total"><td>All messages</td><td></td><td class="num">{h["messages_seen"]:,}</td>'
              f'<td class="num">{h["share_passing"]}%</td><td>Every message, forged mail included.</td></tr>')
    return ('<section class="tbl-scroll" tabindex="0" aria-label="Sending sources">'
            '<table class="tbl"><thead><tr><th scope="col">Source</th><th scope="col">Sends</th>'
            '<th scope="col" class="num">Messages</th><th scope="col" class="num">Pass rate</th><th scope="col">Verdict</th></tr></thead>'
            f"<tbody>{rows_}</tbody></table></section>")


def sample_daily_table():
    rows_ = "".join(f'<tr><td class="num">{d["day"]}</td><td>{short_date(date.fromisoformat(d["date"]))}</td><td>p={d["policy"]}</td>'
                    f'<td class="num">{d["messages"]}</td><td class="num">{d["pass"]}</td><td class="num">{d["share_pass"]}%</td></tr>'
                    for d in SAMPLE["days"])
    return ('<section class="tbl-scroll" tabindex="0" aria-label="Daily figures">'
            '<table class="tbl"><thead><tr><th scope="col" class="num">Day</th><th scope="col">Date</th>'
            '<th scope="col">Policy</th><th scope="col" class="num">Messages</th><th scope="col" class="num">Passed</th>'
            f'<th scope="col" class="num">Share</th></tr></thead><tbody>{rows_}</tbody></table></section>')


S_T = SAMPLE["timeline"]
S_LD = SAMPLE["long_dates"]
SAMPLE_STATS_NOTE = (f"Your mail means the three services that send as the domain: Google Workspace, Zoho Invoice and Mailchimp. "
                     f"Forged messages spotted counts the forged messages found in the reports. Until day {S_T['enforcement_day']} "
                     f"the policy was p=none, so they were only reported; from day {S_T['enforcement_day']}, providers were asked "
                     f"to send them to spam.")
# The preview beside the price on the email security page: the dashboard's line, drawn from data.json, and the
# top of page 2 of the PDF, made by tools/make_previews.py. The image's size is fixed here, and
# tests/test_diagrams.py checks it against the file.
PREVIEW_IMG = ("security/sample/report-page-2.webp", "security/sample/report-page-2@2x.webp", 360, 158)


def sample_preview():
    src, src2, w, h = PREVIEW_IMG
    chart = diagrams.mini_chart("pv-chart", SAMPLE["days"], S_T["enforcement_day"], "Preview of the sample dashboard. " + chart_summary())
    return f"""<div class="preview">
    <figure class="pv">{chart}<figcaption><a href="{{up}}security/sample/dashboard/">Sample dashboard</a></figcaption></figure>
    <figure class="pv"><img src="{{up}}{src}" srcset="{{up}}{src} 1x, {{up}}{src2} 2x" width="{w}" height="{h}" loading="lazy" alt="Top of page 2 of the sample report, under the label Sample for a fictional business: the summary for the owner, starting with what was wrong."><figcaption><a href="{{up}}security/sample/">Sample report</a></figcaption></figure>
  </div>"""


SAMPLE_INDEX = f"""
{SAMPLE_FLAG}
<header class="case-head">
  <p class="crumb mono"><a href="{{up}}security/">email security</a> /</p>
  <h1>Sample report</h1>
  <p class="sub">What a client receives for the ₹2,999 setup, shown for an invented business, {SAMPLE["business"]}, on the reserved domain {SAMPLE["domain"]}. Every name, number and address in it is made up.</p>
</header>

<section class="sec">
  {lead("The business")}
  <dl class="record">
    <dt>Email</dt><dd>Google Workspace</dd>
    <dt>DNS</dt><dd>Hosted at the domain registrar</dd>
    <dt>Also sending</dt><dd>Zoho Invoice for invoices and payment reminders, and Mailchimp for a weekly newsletter</dd>
    <dt>Found</dt><dd>A correct SPF record plus a stray second one left by an old web host, so SPF failed for every message. DKIM never switched on in Google Workspace. No DMARC record.</dd>
  </dl>
</section>

<section class="sec">
  {lead("What happened")}
  <ol class="steps">
    <li><b>Day 1, {S_LD["setup_call"]}.</b> The two SPF records were merged into one, Google Workspace DKIM was switched on, and DMARC was published at p=none with daily reports.</li>
    <li><b>Day {S_T["zoho_dkim_day"]}.</b> Zoho Invoice's DKIM record went live, so invoices started passing.</li>
    <li><b>Day {S_T["mailchimp_dkim_day"]}.</b> Mailchimp's DKIM records went live. The day 4 newsletter had gone out just before, and most of it failed.</li>
    <li><b>Day {S_T["enforcement_day"]}, {S_LD["enforcement"]}.</b> Three weeks of reports showed every real sender passing, so DMARC moved to p=quarantine.</li>
    <li><b>Next.</b> After another month of clean reports, the recommendation is p=reject.</li>
  </ol>
</section>

<section class="sec">
  {lead("Results")}
  {sample_stats()}
  <p class="soft">{SAMPLE_STATS_NOTE}</p>
</section>

<section class="sec">
  {lead("The files")}
  <ul class="files">
    <li><a href="{{up}}security/sample/report.pdf">Report</a><span class="mono">PDF{file_size("report.pdf")}</span><p>The owner's summary, findings, before and after records, the checks passing, what to do from now on, and a technical appendix.</p></li>
    <li><a href="{{up}}security/sample/records.xlsx">Records</a><span class="mono">Excel{file_size("records.xlsx")}</span><p>Every sending service, every DNS change with its old value and how to undo it, the checks, the daily DMARC figures, and a glossary.</p></li>
    <li><a href="{{up}}security/sample/dashboard/">Dashboard</a><span class="mono">web page</span><p>Three weeks of DMARC reports in one chart and a table.</p></li>
    <li><a href="{{up}}security/sample/data.json">Data</a><span class="mono">JSON{file_size("data.json")}</span><p>The figures behind all three, generated by one script so they always match.</p></li>
  </ul>
</section>

<section class="sec">
  {lead("For your business")}
  <p>Your report would follow the same layout, with your own records and figures. The first check is free.</p>
  <p class="cta"><a class="btn" href="{ENQUIRY_HREF}" data-enquiry>Ask about your domain</a><a href="{{up}}security/#check">check your domain first</a></p>
  {WEBMAIL}
</section>
"""

SAMPLE_DASHBOARD = f"""
{SAMPLE_FLAG}
<header class="case-head">
  <p class="crumb mono"><a href="{{up}}security/">email security</a> / <a href="{{up}}security/sample/">sample report</a> /</p>
  <h1>DMARC dashboard</h1>
  <p class="sub">Three weeks of DMARC reports for {SAMPLE["domain"]}, from the setup call on {S_LD["setup_call"]} to enforcement on {S_LD["enforcement"]}.</p>
</header>

<section class="sec">
  {lead("Headline figures")}
  {sample_stats()}
  <p class="soft">{SAMPLE_STATS_NOTE}</p>
</section>

<section class="sec">
  {lead("Share of mail passing DMARC, by day")}
  <figure class="fig">
    <svg class="chart v-wide" viewBox="0 0 560 264" role="img" aria-labelledby="dm-t"><title id="dm-t">{chart_summary()}</title>
        {sample_chart("wide")}
    </svg>
    <svg class="chart v-tall" viewBox="0 0 300 288" width="300" height="288" role="img" aria-labelledby="dm-tt"><title id="dm-tt">{chart_summary()}</title>
        {sample_chart("tall")}
    </svg>
    <figcaption>Each point is one day of reports. The deep dip on day 4 is the newsletter, sent just before Mailchimp's DKIM records went live. The dips on days 6 and 13 are Sundays, when little real mail went out, so a few forged messages made up a large share. Hover over a point for that day's figures.</figcaption>
  </figure>
  <details class="daily"><summary>Daily figures as a table</summary>{sample_daily_table()}</details>
</section>

<section class="sec">
  {lead("Sources")}
  {sample_sources_table()}
  <p class="soft">The {SAMPLE["headline"]["share_passing"]}% counts every message: the {SAMPLE["headline"]["forged_spotted"]} forged ones, which are meant to fail, and mail sent before Zoho Invoice and Mailchimp had their DKIM records. Every message from both services has passed since.</p>
</section>

<nav class="pager" aria-label="Sample report"><a href="{{up}}security/sample/"><span class="mono">back to</span>Sample report</a><a class="next" href="{{up}}security/sample/report.pdf"><span class="mono">read</span>The full report (PDF)</a></nav>
"""

# ---------------------------------------------------------------- BUILD
HOME = HOME.replace("<!--POSTS-->", post_list())
SECURITY = SECURITY.replace("<!--PREVIEW-->", sample_preview())

DESC_HOME = "Pranav H Nair studies computer science at IIT Jodhpur and builds backend systems with security in mind. Projects, writing, and email security fixes for small businesses."
page("", "home", "Pranav H Nair, IIT Jodhpur", DESC_HOME, HOME)
page("projects/", "projects", "Work | Pranav H Nair", "EPIC at EPL Limited, buffer management and indexing for toyDB, the MOD-U-GO exam platform, research in progress, and smaller projects.", PROJECTS_PAGE)
page("projects/epic/", "projects", "EPIC | Pranav H Nair", "EPIC, an IT ticketing platform built for EPL Limited, and the security controls that protect it.", EPIC)
page("projects/toydb/", "projects", "toyDB buffer management and indexing | Pranav H Nair", "A buffer manager, slotted pages and B+ tree bulk loading for toyDB, with measured results.", TOYDB)
page("projects/mod-u-go/", "projects", "MOD-U-GO | Pranav H Nair", "MOD-U-GO, an online exam platform built by a team of four, and the parts Pranav wrote.", MUG)
page("writing/", "writing", "Writing | Pranav H Nair", "Plain-language notes on email security and the systems I build.", WRITING_INDEX)
for _p in POSTS:
    page(f"writing/{_p['slug']}/", "writing", f"{_p['title']} | Pranav H Nair", _p["description"], post_page(_p), published=_p["date"])
page("security/", "security", "Email security | Pranav H Nair", "Check your domain's SPF, DKIM and DMARC for free, and get them fixed for a flat fee of 2,999 rupees.", SECURITY)
page("security/sample/", "security", "Sample email security report | Pranav H Nair", "A complete sample of the email security deliverable, for a fictional business: the report, the records spreadsheet and a DMARC dashboard.", SAMPLE_INDEX)
page("security/sample/dashboard/", "security", "Sample DMARC dashboard | Pranav H Nair", "Three weeks of DMARC reports for a fictional business, from setup to enforcement.", SAMPLE_DASHBOARD)
page("contact/", "contact", "Contact | Pranav H Nair", "Contact Pranav H Nair about internships, projects or email security.", CONTACT, csp=CSP_CONTACT)
page("404.html", None, "Page not found | Pranav H Nair", "This page doesn't exist.", NOT_FOUND, not_found=True)


# ---------------------------------------------------------------- REDIRECTS
# Pages used to be built as name.html. Those addresses may have been shared, so each keeps a tiny page
# that sends the visitor on to the new address at once. It has no script, so the site-wide CSP covers
# it; robots noindex and the canonical link point search engines at the new address. Stubs are never
# in the sitemap, the feed or the Ctrl K menu.
def redirect_stub(old, route):
    rel = posixpath.relpath(route, posixpath.dirname(old) or ".") + "/"
    write(ROOT / old, f"""<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta http-equiv="refresh" content="0; url={rel}">
<meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Moved: {escape(TITLES[route])}</title>
<link rel="canonical" href="{public_url(route)}">
</head>
<body>
<p>This page has moved to <a href="{rel}">{public_url(route)}</a>.</p>
</body>
</html>
""")


MOVED = {"projects.html": "projects/", "projects/epic.html": "projects/epic/", "projects/toydb.html": "projects/toydb/",
         "projects/mod-u-go.html": "projects/mod-u-go/", "security.html": "security/",
         "security/sample/dashboard.html": "security/sample/dashboard/", "contact.html": "contact/"}
MOVED.update({f"writing/{p['slug']}.html": f"writing/{p['slug']}/" for p in POSTS})
for _old, _route in MOVED.items():
    redirect_stub(_old, _route)

write(ROOT / "writing" / "feed.xml", atom_feed())
write(ROOT / "assets" / "favicon.svg", FAVICON)
write(ROOT / "site.webmanifest", json.dumps({
    "name": AUTHOR, "short_name": "Pranav", "start_url": "/", "scope": "/", "display": "browser",
    "background_color": "#FAF8F5", "theme_color": "#14213D",
    "icons": [{"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
              {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=2) + "\n")
write(ROOT / "sitemap.xml",
      '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join(f"  <url><loc>{public_url(p)}</loc></url>\n" for p in PAGES)
      + "</urlset>\n")
write(ROOT / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
write(ROOT / ".nojekyll", "")  # serve files as-is; skip GitHub's Jekyll step
print(f"built {len(PAGES) + 1} pages")
