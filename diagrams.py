"""Inline SVG diagrams, drawn by build.py in the site's style.

Every diagram here:
- takes its colours only from CSS classes in assets/site.css, so it follows the light and dark themes;
- has role="img" and a <title> that says in full what it shows, for screen readers and with images off;
- has width, height and a viewBox, so the browser reserves its space before it renders (no layout shift);
- starts every id with the prefix it is given, so two copies on one page never clash.

Wide diagrams come in two layouts from the same function: a horizontal one, shown from
641 px, and a vertical one for phones. Labels are at least 13.5 units in both, so none
renders smaller than about 10 px on a 320 px screen.

Posts place a diagram with a line of its own: <!-- diagram: name -->. See POST_DIAGRAMS.
"""
import re
from html import escape

LABEL = 13.5   # the smallest text in a wide or tall layout
NAME = 15.5    # names of boxes and checkpoints


def _e(s):
    return escape(str(s), quote=True)


def _n(x):
    """A coordinate with at most two decimals and no trailing zeros, so the output stays short and stable."""
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


# 24-unit line icons, drawn with stroke only. Centre is (12, 12).
ICONS = {
    "envelope": '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3.5 7.5l8.5 6 8.5-6"/>',
    "list": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 8.5l1.5 1.5 3-3M8.5 15h7"/>',
    "seal": '<circle cx="12" cy="10" r="6"/><circle cx="12" cy="10" r="2.5"/><path d="M8.6 14.8L7.5 21l4.5-2.4 4.5 2.4-1.1-6.2"/>',
    "guard": '<path d="M12 3l7 3v5.5c0 4.3-3 7.6-7 9.5-4-1.9-7-5.2-7-9.5V6z"/>',
    "inbox": '<path d="M4 13l2.5-7h11L20 13v6H4z"/><path d="M4 13h4.5l1.5 2.5h4l1.5-2.5H20"/>',
    "person": '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c.8-3.8 3.6-6 7-6s6.2 2.2 7 6"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "grade": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 9l2 2 4-4M8.5 16h7"/>',
    "disk": '<path d="M5 6c0-1.7 3.1-3 7-3s7 1.3 7 3v12c0 1.7-3.1 3-7 3s-7-1.3-7-3z"/><path d="M5 6c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
    "dns": '<rect x="3" y="4" width="18" height="7" rx="1.5"/><rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M7 7.5h.01M7 16.5h.01"/>',
    # the five steps of the service, on the email security page
    "check": '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/>',
    "summary": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 8h7M8.5 12h7M8.5 16h4"/>',
    "screen": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8.5 20h7M12 16v4"/>',
    "rupee": '<path d="M7 4.5h10M7 8.5h10M9.5 4.5c3.3 0 5 1.6 5 4s-1.7 4-5 4H7.5l7 7"/>',
    "enforce": '<path d="M12 3l7 3v5.5c0 4.3-3 7.6-7 9.5-4-1.9-7-5.2-7-9.5V6z"/><path d="M9 12l2 2 4-4"/>',
}


def icon_svg(name):
    """A decorative icon for use next to real text: hidden from screen readers."""
    return (f'<svg class="ico" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false" '
            f'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


class Svg:
    def __init__(self, pid, w, h, title):
        self.pid, self.w, self.h, self.title = pid, w, h, title
        self.parts, self.markers = [], set()

    def add(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, cls, rx=6):
        self.add(f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{_n(rx)}" class="{cls}"/>')

    def circle(self, cx, cy, r, cls):
        self.add(f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(r)}" class="{cls}"/>')

    def text(self, x, y, s, size=LABEL, cls="t-ink", anchor=None, bold=False, mono=False):
        a = f' text-anchor="{anchor}"' if anchor else ""
        b = ' font-weight="700"' if bold else ""
        self.add(f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}"{a}{b} class="{cls}{" d-mono" if mono else ""}">{_e(s)}</text>')

    def lines(self, x, y, rows, size=LABEL, lh=None, **kw):
        lh = lh or size * 1.3
        for i, r in enumerate(rows):
            self.text(x, y + i * lh, r, size, **kw)

    def path(self, d, cls="d-line", arrow=None):
        m = ""
        if arrow:
            self.markers.add(arrow)
            m = f' marker-end="url(#{self.pid}-{arrow})"'
        self.add(f'<path d="{d}" class="{cls}"{m}/>')

    def icon(self, name, cx, cy, size=28, cls="d-icon"):
        k = size / 24
        self.add(f'<g transform="translate({_n(cx - size / 2)} {_n(cy - size / 2)}) scale({_n(k)})" class="{cls}">{ICONS[name]}</g>')

    def mark(self, cx, cy, ok, r=10):
        """A pass or fail badge: a filled circle with a tick or a cross drawn in the card colour."""
        self.circle(cx, cy, r, "d-ok" if ok else "d-bad")
        k = r / 10
        if ok:
            d = f"M{_n(cx - 4.5 * k)} {_n(cy + .2 * k)}l{_n(3 * k)} {_n(3 * k)} {_n(6 * k)}-{_n(6.5 * k)}"
        else:
            d = f"M{_n(cx - 4 * k)} {_n(cy - 4 * k)}l{_n(8 * k)} {_n(8 * k)}M{_n(cx + 4 * k)} {_n(cy - 4 * k)}l-{_n(8 * k)} {_n(8 * k)}"
        self.add(f'<path d="{d}" class="d-mark"/>')

    def render(self, layout=None):
        cls = "diagram" + (f" v-{layout}" if layout else "")
        defs = ""
        if self.markers:
            heads = {"ah": "d-arrowhead", "ok": "d-ok", "bad": "d-bad"}
            defs = "<defs>" + "".join(
                f'<marker id="{self.pid}-{m}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="{heads[m]}"/></marker>' for m in sorted(self.markers)) + "</defs>"
        return (f'<svg class="{cls}" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" '
                f'aria-labelledby="{self.pid}-t"><title id="{self.pid}-t">{_e(self.title)}</title>{defs}'
                + "".join(self.parts) + "</svg>")


def figure(name, svgs, caption):
    return f'<figure class="fig dg dg-{name}">' + "".join(svgs) + f"<figcaption>{caption}</figcaption></figure>"


def both(name, prefix, draw, caption):
    """The wide and tall layouts of one diagram, each with its own id prefix."""
    return figure(name, [draw("wide", f"{prefix}-w"), draw("tall", f"{prefix}-t")], caption)


# ---------------------------------------------------------------- SPF, DKIM and DMARC as three checkpoints
# The words match "Why your invoices land in spam": the guest list, the seal and the guard.
CHECKPOINTS = [
    ("SPF", "guest list", "list", ["Is the sender on", "the guest list?"]),
    ("DKIM", "seal", "seal", ["Is the seal", "intact?"]),
    ("DMARC", "guard", "guard", ["What should the", "guard do?"]),
]
CHECKPOINTS_TITLE = (
    "How SPF, DKIM and DMARC check an email that claims to come from your domain. Your real email passes three "
    "checkpoints on its way to the inbox. SPF is the guest list: the servers allowed to send email for your domain, so "
    "mail from anywhere else can be flagged. DKIM is the seal: a signature on each email, checked against a public key, "
    "that shows the message came from you and wasn't altered. DMARC is the guard: your instruction to mail providers on "
    "what to do with a message that fails both checks, deliver it, send it to spam, or refuse it. A forged email fails "
    "the guest list and the seal, and with DMARC enforced, the guard sends it to spam or refuses it.")
CHECKPOINTS_CAPTION = (
    "SPF lists the servers allowed to send for you. DKIM signs each email, so changes show. DMARC tells providers what "
    "to do when both fail. A forged email fails both, and with DMARC enforced it goes to spam or is refused.")


def _checkpoints(layout, pid):
    if layout == "wide":
        s = Svg(pid, 640, 300, CHECKPOINTS_TITLE)
        xs, real, fake = [215, 345, 475], 132, 200
        for x, (name, what, ico, cap) in zip(xs, CHECKPOINTS):
            s.rect(x - 58, 8, 116, 86, "d-box")
            s.icon(ico, x, 34)
            s.text(x, 70, name, NAME, anchor="middle", bold=True)
            s.text(x, 87, what, LABEL, "t-mut", anchor="middle")
            s.path(f"M{x} 100V226", "d-gate")
            s.lines(x, 250, cap, LABEL, 17.5, cls="t-mut", anchor="middle")
        for y, label in ((real, "Your email"), (fake, "Forged email")):
            s.icon("envelope", 50, y - 6, 30)
            s.text(50, y + 24, label, LABEL, "t-mut", anchor="middle")
        s.path(f"M82 {real}H566", "d-flow-ok", "ok")
        for x in xs:
            s.mark(x, real, True)
        s.icon("inbox", 600, real - 6, 30)
        s.text(600, real + 24, "Inbox", LABEL, "t-mut", anchor="middle")
        s.path(f"M82 {fake}H{xs[2] - 12}", "d-flow-bad")
        s.mark(xs[0], fake, False)
        s.mark(xs[1], fake, False)
        s.path(f"M{xs[2] + 13} {fake}H566", "d-flow-bad", "bad")
        s.icon("guard", xs[2], fake, 24, "d-icon-bad")
        s.text(600, fake - 4, "Spam or", LABEL, "t-bad", anchor="middle", bold=True)
        s.text(600, fake + 13, "refused", LABEL, "t-bad", anchor="middle", bold=True)
        return s.render("wide")
    s = Svg(pid, 300, 590, CHECKPOINTS_TITLE)
    real, fake, ys = 40, 108, [168, 300, 432]
    for x, label in ((real, ["Your", "email"]), (fake, ["Forged", "email"])):
        s.icon("envelope", x, 26, 30)
        s.lines(x, 62, label, LABEL, 17, cls="t-mut", anchor="middle")
    for y, (name, what, ico, cap) in zip(ys, CHECKPOINTS):
        s.path(f"M10 {y}H140", "d-gate")
        s.rect(144, y - 44, 150, 112, "d-box")
        s.icon(ico, 170, y - 18, 26)
        s.text(192, y - 20, name, NAME, bold=True)
        s.text(192, y - 3, what, LABEL, "t-mut")
        s.lines(156, y + 24, cap, LABEL, 17.5, cls="t-mut")
    s.path(f"M{real} 92V{530 - 26}", "d-flow-ok", "ok")
    for y in ys:
        s.mark(real, y, True)
    s.icon("inbox", real, 534, 30)
    s.text(real, 566, "Inbox", LABEL, "t-mut", anchor="middle")
    s.path(f"M{fake} 92V{ys[2] - 12}", "d-flow-bad")
    s.mark(fake, ys[0], False)
    s.mark(fake, ys[1], False)
    s.icon("guard", fake, ys[2], 24, "d-icon-bad")
    s.path(f"M{fake} {ys[2] + 13}V{530 - 26}", "d-flow-bad", "bad")
    s.text(fake, 540, "Spam or", LABEL, "t-bad", anchor="middle", bold=True)
    s.text(fake, 557, "refused", LABEL, "t-bad", anchor="middle", bold=True)
    return s.render("tall")


def checkpoints(prefix):
    """Used on the email security page and in "Why your invoices land in spam"."""
    return both("checkpoints", prefix, _checkpoints, CHECKPOINTS_CAPTION)


# ---------------------------------------------------------------- two SPF records
SPF_TITLE = (
    "Why two SPF records make every message fail. A domain may have only one SPF record. Here it has two: one added "
    "years ago by an old web host, and one added later for Google Workspace. With two records, neither counts, so SPF "
    "fails for every message the business sends, from its mailbox, its invoicing tool and its newsletter. The fix is to "
    "merge them into one record that lists every sender, and SPF can pass again.")
SPF_CAPTION = (
    "Two SPF records cancel each other out, so SPF fails for every service. Merging them into one record that lists "
    "every sender fixes it.")
SENDERS = ["Your mailbox", "Invoicing tool", "Newsletter"]


def _record(s, x, y, w, label):
    s.rect(x, y, w, 42, "d-cell", 5)
    s.text(x + 12, y + 18, "v=spf1 …", LABEL, mono=True)
    s.text(x + 12, y + 35, label, LABEL, "t-mut")


def _spf(layout, pid):
    if layout == "wide":
        s = Svg(pid, 640, 256, SPF_TITLE)
        s.text(10, 18, "Two SPF records", NAME, bold=True)
        _record(s, 10, 32, 240, "Added by an old web host")
        _record(s, 10, 82, 240, "Added for Google Workspace")
        s.path("M258 79H300", "d-flow-bad", "bad")
        s.rect(306, 50, 140, 58, "d-box")
        s.text(376, 74, "Neither counts", LABEL, "t-bad", anchor="middle", bold=True)
        s.text(376, 93, "an error", LABEL, "t-mut", anchor="middle")
        s.path("M452 79H476", "d-flow-bad", "bad")
        s.text(486, 30, "SPF fails for", LABEL, "t-mut")
        for i, name in enumerate(SENDERS):
            y = 56 + i * 28
            s.mark(496, y - 4, False, 9)
            s.text(512, y + 1, name, LABEL)
        s.path("M10 152H630", "d-gate")
        s.text(10, 186, "The fix: one record", NAME, bold=True)
        _record(s, 10, 200, 240, "Lists every sender")
        s.path("M258 221H300", "d-flow-ok", "ok")
        s.rect(306, 192, 140, 58, "d-box")
        s.text(376, 216, "One valid record", LABEL, "t-ok", anchor="middle", bold=True)
        s.text(376, 235, "SPF can pass", LABEL, "t-mut", anchor="middle")
        s.mark(470, 221, True)
        return s.render("wide")
    s = Svg(pid, 300, 532, SPF_TITLE)
    s.text(10, 18, "Two SPF records", NAME, bold=True)
    _record(s, 10, 30, 280, "Added by an old web host")
    _record(s, 10, 80, 280, "Added for Google Workspace")
    s.path("M150 128V150", "d-flow-bad", "bad")
    s.rect(70, 154, 160, 52, "d-box")
    s.text(150, 176, "Neither counts", LABEL, "t-bad", anchor="middle", bold=True)
    s.text(150, 194, "an error", LABEL, "t-mut", anchor="middle")
    s.path("M150 210V230", "d-flow-bad", "bad")
    s.text(10, 252, "SPF fails for", LABEL, "t-mut")
    for i, name in enumerate(SENDERS):
        y = 278 + i * 26
        s.mark(20, y - 4, False, 9)
        s.text(36, y + 1, name, LABEL)
    s.path("M10 360H290", "d-gate")
    s.text(10, 390, "The fix: one record", NAME, bold=True)
    _record(s, 10, 402, 280, "Lists every sender")
    s.path("M150 450V470", "d-flow-ok", "ok")
    s.rect(70, 474, 160, 52, "d-box")
    s.text(150, 496, "One valid record", LABEL, "t-ok", anchor="middle", bold=True)
    s.text(150, 514, "SPF can pass", LABEL, "t-mut", anchor="middle")
    return s.render("tall")


def spf_two_records(prefix):
    return both("spf", prefix, _spf, SPF_CAPTION)


# ---------------------------------------------------------------- monitor, then enforce
MONITOR_TITLE = (
    "Monitor, then enforce. For the first weeks, three in this example, DMARC stays at p=none: reports arrive every day "
    "and nothing is blocked, while you check that every real sender passes. Once they all pass, the policy moves to "
    "p=quarantine, which asks mail providers to send failing mail to spam, and later to p=reject, which asks them to "
    "refuse it.")
MONITOR_CAPTION = (
    "At p=none, reports arrive and nothing is blocked. Once every real sender passes, after two to four weeks (three "
    "here), move to p=quarantine, then p=reject.")


def _monitor(layout, pid):
    if layout == "wide":
        s = Svg(pid, 640, 240, MONITOR_TITLE)
        s.text(14, 20, "Monitor", NAME, bold=True)
        s.text(392, 20, "Enforce", NAME, bold=True)
        s.rect(10, 34, 366, 96, "d-accent")
        s.text(26, 62, "p=none", NAME, mono=True, bold=True)
        s.lines(26, 86, ["Reports arrive every day.", "Nothing is blocked."], LABEL, 18, cls="t-ink")
        s.rect(386, 34, 124, 96, "d-box")
        s.text(398, 62, "p=quarantine", LABEL, mono=True, bold=True)
        s.lines(398, 86, ["Failing mail", "goes to spam."], LABEL, 18, cls="t-mut")
        s.rect(518, 34, 112, 96, "d-box")
        s.text(530, 62, "p=reject", LABEL, mono=True, bold=True)
        s.lines(530, 86, ["Failing mail", "is refused."], LABEL, 18, cls="t-mut")
        s.path("M10 156H630", "d-axis")
        for x, label in ((10, "Week 1"), (132, "Week 2"), (254, "Week 3"), (386, "Week 4"), (518, "Later")):
            s.path(f"M{x} 150V162", "d-axis")
            s.text(x + 4, 180, label, LABEL, "t-mut")
        s.path("M386 194V164", "d-line")
        s.mark(386, 206, True)
        s.text(403, 211, "Every real sender passes", LABEL, "t-ink")
        return s.render("wide")
    s = Svg(pid, 300, 400, MONITOR_TITLE)
    s.path("M22 14V386", "d-axis")
    blocks = [
        (14, 110, "d-accent", "Weeks 1 to 3", "p=none", ["Reports arrive every day.", "Nothing is blocked."], "t-ink"),
        (170, 96, "d-box", "Week 4", "p=quarantine", ["Failing mail goes to spam."], "t-mut"),
        (286, 96, "d-box", "Later", "p=reject", ["Failing mail is refused."], "t-mut"),
    ]
    for y, h, cls, when, policy, rows, tc in blocks:
        s.path(f"M16 {y + 18}H28", "d-axis")
        s.rect(40, y, 254, h, cls)
        s.text(54, y + 24, when, LABEL, "t-mut")
        s.text(54, y + 48, policy, NAME, mono=True, bold=True)
        s.lines(54, y + 74, rows, LABEL, 18, cls=tc)
    s.mark(22, 147, True)
    s.text(40, 152, "Every real sender passes", LABEL, "t-ink")
    return s.render("tall")


def monitor_enforce(prefix):
    return both("monitor", prefix, _monitor, MONITOR_CAPTION)


# ---------------------------------------------------------------- toyDB: how full the leaves are
LEAVES_TITLE = (
    "B+ tree leaves for the same 17,813 keys, one square per leaf, shaded by how full it is. Inserting keys one at a "
    "time splits full leaves in half, so the tree has a root and 109 leaves, 64.3 percent full on average. Bulk loading "
    "fills each leaf in turn, so the tree has a root and 71 leaves, 98.8 percent full.")
LEAVES_CAPTION = (
    "One square per leaf, shaded by how full it is (insert-built leaves at their 64.3% average). Key-by-key insertion "
    "leaves 109 leaves about two-thirds full; bulk loading packs 71 leaves almost full.")


def _leaf_grid(s, x0, y0, n, fill, cols=11, size=20, gap=3):
    for i in range(n):
        x, y = x0 + (i % cols) * (size + gap), y0 + (i // cols) * (size + gap)
        s.rect(x, y, size, size, "d-cell", 2)
        h = size * fill
        s.rect(x, y + size - h, size, h, "d-fill", 2)


def _leaves(layout, pid):
    groups = [("Inserted key by key", "a root and 109 leaves", 109, .643, "64.3% full on average"),
              ("Bulk loaded", "a root and 71 leaves", 71, .988, "98.8% full")]
    if layout == "wide":
        s = Svg(pid, 640, 330, LEAVES_TITLE)
        for gx, (name, sub, n, fill, note) in zip((20, 360), groups):
            s.text(gx, 22, name, NAME, bold=True)
            s.text(gx, 42, sub, LABEL, "t-mut")
            _leaf_grid(s, gx, 58, n, fill)
            rows = -(-n // 11)
            s.text(gx, 58 + rows * 23 + 18, note, LABEL, "t-ink", bold=True)
        return s.render("wide")
    s = Svg(pid, 300, 620, LEAVES_TITLE)
    y = 22
    for name, sub, n, fill, note in groups:
        s.text(25, y, name, NAME, bold=True)
        s.text(25, y + 20, sub, LABEL, "t-mut")
        _leaf_grid(s, 25, y + 36, n, fill)
        rows = -(-n // 11)
        s.text(25, y + 36 + rows * 23 + 18, note, LABEL, "t-ink", bold=True)
        y += 36 + rows * 23 + 60
    return s.render("tall")


def leaf_fill(prefix):
    return both("leaves", prefix, _leaves, LEAVES_CAPTION)


# ---------------------------------------------------------------- toyDB: a quiet pool and a busy one
POOLS_TITLE = (
    "The same 18,030 index page updates in two buffer pool situations, each with 50 frames. Building from the finished "
    "heap file, 140 of the updates reached the disk, and only 30 index pages were ever read back. Building while loading "
    "the heap file, heap pages and index pages take turns in the same frames; dirty index pages are pushed out, written "
    "and read back, and 16,168 of the updates reached the disk.")
POOLS_CAPTION = (
    "The same 18,030 page updates. Building from the finished heap file, 140 reached the disk. Building while loading "
    "the heap file, heap and index pages took turns in the 50 frames, and 16,168 did.")


def _pool(s, x0, y0, busy):
    for i in range(50):
        x, y = x0 + (i % 10) * 19, y0 + (i // 10) * 19
        cls = ("d-accent" if (i + i // 10) % 2 else "d-cell") if busy else "d-cell"
        s.rect(x, y, 16, 16, cls, 2)


def _pool_panel(s, x, y, w, busy):
    name, sub, writes, note = (
        ("Busy pool", "while loading the heap file", 16168, ["Dirty index pages pushed out", "by heap pages, then read back."])
        if busy else ("Quiet pool", "from the finished heap file", 140, ["Only 30 index pages were", "read back from disk."]))
    s.text(x, y + 18, name, NAME, bold=True)
    s.text(x, y + 38, sub, LABEL, "t-mut")
    _pool(s, x, y + 54, busy)
    if busy:
        s.rect(x, y + 160, 12, 12, "d-cell", 2)
        s.text(x + 18, y + 171, "heap", LABEL, "t-mut")
        s.rect(x + 66, y + 160, 12, 12, "d-accent", 2)
        s.text(x + 84, y + 171, "index", LABEL, "t-mut")
    else:
        s.text(x, y + 171, "50 frames", LABEL, "t-mut")
    s.text(x, y + 204, "Updates that reached the disk", LABEL, "t-mut")
    s.rect(x, y + 214, w, 14, "d-cell", 3)
    s.rect(x, y + 214, max(3, w * writes / 18030), 14, "d-fill", 3)
    s.text(x, y + 248, f"{writes:,} of 18,030", NAME, bold=True)
    s.lines(x, y + 272, note, LABEL, 18, cls="t-mut")


def _pools(layout, pid):
    if layout == "wide":
        s = Svg(pid, 640, 320, POOLS_TITLE)
        _pool_panel(s, 10, 0, 280, False)
        _pool_panel(s, 340, 0, 280, True)
        return s.render("wide")
    s = Svg(pid, 300, 640, POOLS_TITLE)
    _pool_panel(s, 10, 0, 280, False)
    s.path("M10 318H290", "d-gate")
    _pool_panel(s, 10, 330, 280, True)
    return s.render("tall")


def buffer_pools(prefix):
    return both("pools", prefix, _pools, POOLS_CAPTION)


# ---------------------------------------------------------------- the three parts of a DMARC report
REPORT_PARTS = [
    ("report_metadata", ["org_name mail.receiver.example", "begin 1790812800", "end 1790899199"],
     ["Who sent the report, and the period", "it covers, in seconds since", "1 January 1970."]),
    ("policy_published", ["domain shop.example", "p none"],
     ["Your DMARC record as the", "provider saw it."]),
    ("record", ["source_ip 192.0.2.17", "count 42", "disposition none", "dkim pass, spf fail"],
     ["One group of messages: where they", "came from, how many there were,", "and their results. A busy report", "has many."]),
]
REPORT_TITLE = (
    "The three parts of a DMARC aggregate report. report_metadata says who sent the report and which period it covers, "
    "in seconds since 1 January 1970. policy_published is your DMARC record as the provider saw it. Each record covers a "
    "group of messages: the IP address they came from, how many there were, and their results; in the example, 42 "
    "messages from 192.0.2.17 passed DKIM and failed SPF alignment, with a disposition of none.")
REPORT_CAPTION = "The example report above, part by part. A busy report has many records."


def _report(layout, pid):
    if layout == "wide":
        s = Svg(pid, 640, 0, REPORT_TITLE)
        y = 8
        for tag, rows, note in REPORT_PARTS:
            h = 40 + len(rows) * 20
            s.rect(10, y, 330, h, "d-cell", 6)
            s.text(24, y + 24, f"<{tag}>", LABEL, "t-ink", bold=True, mono=True)
            s.lines(36, y + 46, rows, LABEL, 20, cls="t-mut", mono=True)
            s.path(f"M342 {y + 20}H372", "d-line")
            s.circle(342, y + 20, 3, "d-dot")
            s.lines(382, y + 25, note, LABEL, 18, cls="t-ink")
            y += max(h, len(note) * 18 + 16) + 18
        s.h = y - 10
        return s.render("wide")
    s = Svg(pid, 300, 0, REPORT_TITLE)
    y = 8
    for tag, rows, note in REPORT_PARTS:
        h = 40 + len(rows) * 20
        s.rect(6, y, 288, h, "d-cell", 6)
        s.text(18, y + 24, f"<{tag}>", LABEL, "t-ink", bold=True, mono=True)
        s.lines(26, y + 46, rows, LABEL, 20, cls="t-mut", mono=True)
        s.lines(10, y + h + 24, note, LABEL, 18, cls="t-ink")
        y += h + 24 + len(note) * 18 + 18
    s.h = y - 24
    return s.render("tall")


def report_parts(prefix):
    return both("report", prefix, _report, REPORT_CAPTION)


# ---------------------------------------------------------------- small pictures beside the home page projects
THUMB_W, THUMB_H, THUMB = 200, 130, 14.5


def thumb(name, pid):
    s = {"epic": _thumb_epic, "toydb": _thumb_toydb, "modugo": _thumb_modugo}[name](pid)
    return s.render()


def _thumb_epic(pid):
    s = Svg(pid, THUMB_W, THUMB_H, "EPIC's architecture in miniature: staff sign in through Microsoft Entra ID, and their "
            "requests pass through Nginx to a FastAPI service that stores data in Microsoft SQL Server.")
    s.rect(2, 2, 92, 26, "d-box", 4)
    s.text(48, 20, "Staff", THUMB, anchor="middle", bold=True)
    s.rect(106, 2, 92, 26, "d-box", 4)
    s.text(152, 20, "Entra ID", THUMB, anchor="middle")
    s.path("M94 15H106", "d-line")
    s.rect(2, 36, 196, 26, "d-solid", 4)
    s.text(100, 54, "Nginx", THUMB, "t-on", anchor="middle", bold=True)
    s.rect(2, 70, 196, 26, "d-frame", 4)
    s.text(100, 88, "FastAPI", THUMB, anchor="middle", bold=True)
    s.rect(2, 104, 196, 24, "d-accent", 12)
    s.text(100, 121, "SQL Server", THUMB, anchor="middle")
    return s


def _thumb_toydb(pid):
    s = Svg(pid, THUMB_W, THUMB_H, "toyDB's index leaves: inserting keys one at a time leaves them about two-thirds full, "
            "64.3 percent on average, while bulk loading fills them to 98.8 percent, so the index needs 71 leaves instead of 109.")
    for y, label, pct, n, fill in ((14, "Insert", "64%", 6, .643), (76, "Bulk", "99%", 4, .988)):
        s.text(0, y + 14, label, THUMB, bold=True)
        s.text(0, y + 34, pct, THUMB, "t-mut")
        for i in range(n):
            x = 56 + i * 24
            s.rect(x, y, 20, 40, "d-cell", 2)
            s.rect(x, y + 40 - 40 * fill, 20, 40 * fill, "d-fill", 2)
    return s


def _thumb_modugo(pid):
    s = Svg(pid, THUMB_W, THUMB_H, "MOD-U-GO's exam flow: a student takes the exam in the browser, proctoring watches for "
            "cheating, and the answers are graded.")
    for i, (ico, label) in enumerate((("person", "Student"), ("eye", "Proctoring"), ("grade", "Grading"))):
        y = 4 + i * 44
        s.rect(2, y, 36, 36, "d-box", 6)
        s.icon(ico, 20, y + 18, 24)
        s.text(50, y + 23, label, THUMB + 1, bold=True)
        if i < 2:
            s.path(f"M20 {y + 37}V{y + 43}", "d-line")
    return s


# ---------------------------------------------------------------- the sample dashboard's line, in miniature
def mini_chart(pid, days, enforcement_day, title):
    w, h, x0, x1, y0, yt = 300, 120, 6, 294, 112, 8
    n = len(days)
    X = lambda d: x0 + (d - 1) * (x1 - x0) / (n - 1)
    Y = lambda v: y0 - v / 100 * (y0 - yt)
    s = Svg(pid, w, h, title)
    s.path(f"M{x0} {y0}H{x1}", "d-axis")
    s.path(f"M{x0} {_n(Y(100))}H{x1}", "d-grid")
    s.path(f"M{_n(X(enforcement_day))} {yt}V{y0}", "d-enforce")
    pts = " ".join(f"{_n(X(d['day']))},{_n(Y(d['share_pass']))}" for d in days)
    s.add(f'<polyline points="{pts}" class="d-series"/>')
    return s.render()


# ---------------------------------------------------------------- diagrams placed in posts
POST_DIAGRAMS = {
    "checkpoints": checkpoints,
    "spf-two-records": spf_two_records,
    "monitor-enforce": monitor_enforce,
    "leaf-fill": leaf_fill,
    "buffer-pools": buffer_pools,
    "report-parts": report_parts,
}
MARKER = re.compile(r"(?:<p>)?<!--\s*diagram:\s*([a-z0-9-]+)\s*-->(?:</p>)?")


def expand(html, slug):
    """Replaces each <!-- diagram: name --> line with the diagram. An unknown name stops the build."""
    def sub(m):
        name = m.group(1)
        if name not in POST_DIAGRAMS:
            raise SystemExit(f"{slug}: unknown diagram {name!r}; known: {', '.join(sorted(POST_DIAGRAMS))}")
        return POST_DIAGRAMS[name](f"{slug[:12].rstrip('-')}-{name}")
    return MARKER.sub(sub, html)
