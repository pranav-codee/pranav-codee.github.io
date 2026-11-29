"""Writes the sample deliverables, security/sample/report.pdf and
security/sample/records.xlsx, from security/sample/data.json.

Run after tools/sample_data.py, then run build.py so the overview page picks up
the new file sizes:
    python tools/sample_data.py && python tools/make_sample.py && python build.py

The PDF is built in reportlab's invariant mode, and the spreadsheet gets fixed
document dates and zip timestamps, so rerunning gives byte-identical files.
Every page and every sheet carries the label "Sample for a fictional business".
"""
import io
import json
import re
import zipfile
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab import rl_config

rl_config.invariant = 1  # no timestamps or random IDs in the PDF

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, String  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,  # noqa: E402
                                TableStyle)

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "security" / "sample"
D = json.loads((DIR / "data.json").read_text(encoding="utf-8"))
LABEL = D["label"]
H = D["headline"]
T = D["timeline"]
LD = D["long_dates"]
AUTHOR = "Pranav H Nair"

NAVY = colors.HexColor("#14213D")
INK = colors.HexColor("#14213D")
MUTED = colors.HexColor("#46516B")
RULE = colors.HexColor("#D7DCE4")
WASH = colors.HexColor("#EEF1F5")
BLUE = colors.HexColor("#2F5FB8")
AMBER = colors.HexColor("#7A5000")
AMBER_WASH = colors.HexColor("#FFF4DC")
RED = colors.HexColor("#B42318")
GREEN = colors.HexColor("#17663D")
SEV = {"High": RED, "Medium": AMBER, "Low": MUTED}
STATE = {"Pass": GREEN, "Fail": RED, "Unknown": MUTED}


# ---------------------------------------------------------------- PDF
def styles():
    base = dict(fontName="Helvetica", fontSize=10, leading=14.5, textColor=INK, alignment=TA_LEFT)
    S = {
        "body": ParagraphStyle("body", **base, spaceAfter=6),
        "small": ParagraphStyle("small", **{**base, "fontSize": 8.5, "leading": 11.5, "textColor": MUTED}),
        "cell": ParagraphStyle("cell", **{**base, "fontSize": 8.5, "leading": 11}),
        "cellmono": ParagraphStyle("cellmono", **{**base, "fontName": "Courier", "fontSize": 7.8, "leading": 10}),
        "head": ParagraphStyle("head", **{**base, "fontName": "Helvetica-Bold", "fontSize": 8, "leading": 10, "textColor": colors.white}),
        "h1": ParagraphStyle("h1", **{**base, "fontName": "Helvetica-Bold", "fontSize": 17, "leading": 21, "spaceAfter": 10}),
        "h2": ParagraphStyle("h2", **{**base, "fontName": "Helvetica-Bold", "fontSize": 11.5, "leading": 15, "spaceBefore": 8, "spaceAfter": 4}),
        "title": ParagraphStyle("title", **{**base, "fontName": "Helvetica-Bold", "fontSize": 28, "leading": 34}),
        "sub": ParagraphStyle("sub", **{**base, "fontSize": 13, "leading": 18, "textColor": MUTED}),
        "flag": ParagraphStyle("flag", **{**base, "fontName": "Helvetica-Bold", "fontSize": 11, "textColor": AMBER}),
        "bullet": ParagraphStyle("bullet", **base, leftIndent=12, bulletIndent=2, spaceAfter=4),
    }
    return S


S = styles()
P = lambda text, st="body": Paragraph(escape(text), S[st])
PX = lambda markup, st="body": Paragraph(markup, S[st])  # markup already escaped


def table(rows, widths, mono_cols=(), head=True, extra=()):
    data = []
    for i, r in enumerate(rows):
        if head and i == 0:
            data.append([P(c, "head") for c in r])
        else:
            data.append([c if not isinstance(c, str) else P(c, "cellmono" if j in mono_cols else "cell") for j, c in enumerate(r)])
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
          ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    t.setStyle(TableStyle(st + list(extra)))
    return t


def coloured(text, colour, bold=True):
    face = "Helvetica-Bold" if bold else "Helvetica"
    return PX(f'<font name="{face}" color="{colour.hexval()}">{escape(text)}</font>', "cell")


def on_page(c, doc):
    w, h = A4
    c.saveState()
    c.setFillColor(AMBER_WASH)
    c.rect(0, h - 11 * mm, w, 11 * mm, stroke=0, fill=1)
    c.setFillColor(AMBER)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(18 * mm, h - 7 * mm, LABEL)
    c.setFont("Helvetica", 8.5)
    c.drawRightString(w - 18 * mm, h - 7 * mm, "Every name, number and address in this report is invented.")
    c.setFillColor(MUTED)
    c.setStrokeColor(RULE)
    c.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    c.drawString(18 * mm, 9 * mm, f"{LABEL} | {D['business']} | {D['domain']}")
    c.drawRightString(w - 18 * mm, 9 * mm, f"Page {doc.page}")
    c.restoreState()


def chart():
    """Daily share of mail passing DMARC, drawn with plain shapes."""
    days = D["days"]
    W, Hh = 170 * mm, 62 * mm
    x0, x1, y0, yt = 30, W - 10, 22, Hh - 18
    n = len(days)
    X = lambda d: x0 + 6 + (d - 1) * (x1 - x0 - 12) / (n - 1)
    Y = lambda v: y0 + v / 100 * (yt - y0)
    g = Drawing(W, Hh)
    for v in (0, 25, 50, 75, 100):
        g.add(Line(x0, Y(v), x1, Y(v), strokeColor=INK if v == 0 else RULE, strokeWidth=1 if v == 0 else 0.5))
        g.add(String(x0 - 5, Y(v) - 3, f"{v}%", fontName="Helvetica", fontSize=7, fillColor=MUTED, textAnchor="end"))
    for d in (1, 5, 10, 15, n):
        g.add(String(X(d), y0 - 12, f"day {d}", fontName="Helvetica", fontSize=7, fillColor=MUTED, textAnchor="middle"))
    e = T["enforcement_day"]
    g.add(Line(X(e), y0, X(e), yt + 8, strokeColor=INK, strokeWidth=0.8, strokeDashArray=[3, 3]))
    g.add(String(X(e) - 4, yt + 9, f"p=quarantine from day {e}", fontName="Helvetica-Bold", fontSize=7.5, fillColor=INK, textAnchor="end"))
    pts = []
    for d in days:
        pts += [X(d["day"]), Y(d["share_pass"])]
    g.add(PolyLine(pts, strokeColor=BLUE, strokeWidth=1.5))
    for d in days:
        g.add(Circle(X(d["day"]), Y(d["share_pass"]), 2.2, fillColor=BLUE, strokeColor=colors.white, strokeWidth=0.8))
    return g


def headline_table():
    rows = [[f"Your mail passing DMARC since day {T['mailchimp_dkim_day']}", f"{H['legitimate_share_passing_after_fixes']}%"],
            ["Messages seen", f"{H['messages_seen']:,}"], ["Forged messages spotted", f"{H['forged_spotted']:,}"],
            ["Days monitored", f"{H['days_monitored']}"]]
    t = Table([[P(a, "cell"), PX(f'<font name="Helvetica-Bold" size="12">{b}</font>', "cell")] for a, b in rows],
              colWidths=[60 * mm, 40 * mm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


def bullets(items):
    return [Paragraph(escape(x), S["bullet"], bulletText="•") for x in items]


def make_pdf():
    out = DIR / "report.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm,
                            bottomMargin=20 * mm, title=f"Email security report: {D['domain']} ({LABEL})",
                            author=AUTHOR, subject=LABEL, creator="tools/make_sample.py", invariant=1)
    f = []
    gloss = {g["term"]: g["meaning"] for g in D["glossary"]}
    real_share = H["legitimate_share_passing_after_fixes"]
    real_share = "all" if real_share == 100 else f"{real_share}%"

    # 1. Cover
    f += [Spacer(1, 40 * mm), P(LABEL, "flag"), Spacer(1, 6 * mm), P("Email security report", "title"), Spacer(1, 4 * mm),
          P(f"{D['business']}, {D['domain']}", "sub"), Spacer(1, 18 * mm)]
    cover = [["Prepared for", f"{D['business']} (fictional)"], ["Prepared by", AUTHOR],
             ["First check", LD["audit"]], ["Setup call", LD["setup_call"]], ["Enforcement", LD["enforcement"]],
             ["Report date", LD["report_date"]], ["Period covered", f"{H['days_monitored']} days of DMARC reports"]]
    f += [table(cover, [45 * mm, 100 * mm], head=False), Spacer(1, 16 * mm),
          P("This is a sample. The business, its domain and every figure are invented, and the IP addresses come from "
            "ranges reserved for documentation. It shows the layout and depth of a real report.", "small"),
          PageBreak()]

    # 2. Summary for the owner
    f += [P("Summary for the owner", "h1"), P(D["notes"]["days"], "small"),
          P("What was wrong", "h2"),
          P("Your domain had two SPF records. A domain may have only one, so SPF failed for every message you sent, "
            "including invoices. DKIM, the signature that shows a message really came from you, had never been switched "
            "on in Google Workspace, and Zoho Invoice and Mailchimp were sending as your domain without DKIM records of "
            "their own. There was no DMARC record, so nothing told mail providers what to do with forged mail."),
          P("What it meant for you", "h2"),
          P("Invoices, payment reminders and the newsletter were more likely to land in spam, and it was easy for someone "
            "else to send email that looked like it came from you."),
          P("What changed", "h2"),
          P(f"On {LD['setup_call']} the two SPF records were merged into one, DKIM was switched on for Google Workspace, "
            f"and DMARC was published in monitoring mode (p=none), which collects reports without blocking anything. "
            f"Zoho Invoice's DKIM record went live on day {T['zoho_dkim_day']} and Mailchimp's on day "
            f"{T['mailchimp_dkim_day']}. After three weeks of reports showed every real sender passing, DMARC moved to "
            f"p=quarantine on {LD['enforcement']}."),
          P("Where things stand now", "h2"),
          P(f"Every service that sends as your domain passes. Since day {T['mailchimp_dkim_day']}, {real_share} of the "
            "mail you really sent has passed DMARC. Mail providers are now asked to send forged mail to spam. The next "
            "step, after another month of clean reports, is p=reject, which asks them to refuse it outright."),
          Spacer(1, 3 * mm), P(f"The {H['days_monitored']} days in numbers", "h2"), headline_table(), Spacer(1, 2 * mm),
          P("Your mail means the three services that send as your domain: Google Workspace, Zoho Invoice and "
            f"Mailchimp. Forged messages spotted counts the forged messages found in the reports. Until day "
            f"{T['enforcement_day']} the policy was p=none, so they were only reported; from day {T['enforcement_day']}, "
            "providers were asked to send them to spam.", "small"),
          P("The three records", "h2"),
          table([[t, gloss[t]] for t in ("SPF", "DKIM", "DMARC")], [22 * mm, 152 * mm], head=False),
          PageBreak()]

    # 3. Findings and checks
    rows = [["#", "Severity", "Finding", "What it meant", "Status"]]
    for x in D["findings"]:
        rows.append([str(x["id"]), coloured(x["severity"], SEV[x["severity"]]), x["finding"], x["impact"], x["status"]])
    f += [P("Findings", "h1"),
          P("High: affected every message, or left forged mail unchecked. Medium: affected one sending service. "
            "Low: a tidy-up of something no longer needed.", "small"), Spacer(1, 2 * mm),
          table(rows, [8 * mm, 18 * mm, 42 * mm, 62 * mm, 44 * mm]), Spacer(1, 8 * mm),
          P("Checks before and after", "h2")]
    rows = [["Check", "Before", "", "After", ""]]
    for c in D["checks"]:
        rows.append([c["check"], coloured(c["before"], STATE[c["before"]]), c["before_note"],
                     coloured(c["after"], STATE[c["after"]]), c["after_note"]])
    f += [table(rows, [38 * mm, 18 * mm, 50 * mm, 12 * mm, 56 * mm]), PageBreak()]

    # 4. Records before and after
    f += [P("Records before and after", "h1"), P(D["notes"]["placeholders"], "small"), P("Before", "h2")]
    rows = [["Type", "Host", "Value", "State"]] + [[r["type"], r["host"], r["value"], r["state"]] for r in D["records_before"]]
    f += [table(rows, [17 * mm, 34 * mm, 80 * mm, 43 * mm], mono_cols=(1, 2)), Spacer(1, 4 * mm), P("After", "h2")]
    rows = [["Type", "Host", "Value", "State"]] + [[r["type"], r["host"], r["value"], r["state"]] for r in D["records_after"]]
    f += [table(rows, [17 * mm, 40 * mm, 82 * mm, 35 * mm], mono_cols=(1, 2)), Spacer(1, 4 * mm),
          P("DMARC, step by step", "h2")]
    rows = [["When", "Record", "What it does"]]
    for s in D["dmarc_steps"]:
        rows.append([f"Day {s['day']}" if s["day"] else "Next", s["value"], s["meaning"]])
    f += [table(rows, [16 * mm, 84 * mm, 74 * mm], mono_cols=(1,)), PageBreak()]

    # 5. The checks passing, and what to do from now on
    f += [P("The checks passing", "h1"),
          P("Share of mail passing DMARC each day, from the setup call to enforcement. The dip on day 4 is the newsletter, "
            "sent just before Mailchimp's DKIM records went live. Later dips are days with little real mail, when a few "
            "forged messages made up a large share.", "body"),
          chart(), Spacer(1, 3 * mm)]
    rows = [["Source", "Sends", "Messages", "Pass rate", "Verdict"]]
    for s in D["sources"]:
        rows.append([s["name"], s["role"], f"{s['messages']:,}", f"{s['pass_rate']}%", s["verdict"]])
    rows.append(["All messages", "", f"{H['messages_seen']:,}", f"{H['share_passing']}%", "Every message, forged mail included."])
    f += [table(rows, [30 * mm, 42 * mm, 18 * mm, 18 * mm, 66 * mm],
                extra=[("LINEABOVE", (0, -1), (-1, -1), 1, INK)]), Spacer(1, 2 * mm),
          P(f"The {H['share_passing']}% counts every message: the {H['forged_spotted']} forged ones, which are meant to "
            "fail, and mail sent before Zoho Invoice and Mailchimp had their DKIM records. The pass rates for Zoho "
            "Invoice and Mailchimp include those early days; every message from both has passed since. The unknown "
            "sender is forged mail: it uses your address without access to any of your accounts, which is exactly what "
            "DMARC is there to stop.", "small"),
          Spacer(1, 3 * mm),
          KeepTogether([P("What you need to do from now on", "h2")] + bullets(D["owner_tasks"])), PageBreak()]

    # 6. Technical appendix. The change log uses two rows per change, so long
    # record values get the full width instead of breaking mid-word.
    f += [P("Technical appendix", "h1"), P("DNS change log", "h2")]
    rows, spans = [["Date", "Record", "Host", "How to undo"]], []
    for c in D["dns_changes"]:
        rows.append([date.fromisoformat(c["date"]).strftime("%d %b").lstrip("0"), c["record"], c["host"], c["undo"]])
        rows.append([PX(f'<font name="Helvetica" color="{MUTED.hexval()}">New value: </font>{escape(c["new"])}', "cellmono"), "", "", ""])
        spans.append(len(rows) - 1)
    extra = [x for r in spans for x in (("SPAN", (0, r), (-1, r)), ("LINEBELOW", (0, r - 1), (-1, r - 1), 1, colors.white),
                                         ("TOPPADDING", (0, r), (-1, r), 0), ("BOTTOMPADDING", (0, r), (-1, r), 6))]
    f += [table(rows, [15 * mm, 40 * mm, 52 * mm, 67 * mm], mono_cols=(2,), extra=extra), Spacer(1, 4 * mm),
          P("Sending sources seen in DMARC reports", "h2")]
    rows = [["Source", "IP addresses", "Authorised"]] + [[s["name"], ", ".join(s["ips"]), "Yes" if s["authorised"] else "No"]
                                                         for s in D["sources"]]
    f += [table(rows, [40 * mm, 90 * mm, 44 * mm], mono_cols=(1,)), Spacer(1, 4 * mm), P("Method", "h2"),
          P("Records were read from public DNS before and after each change. DMARC aggregate reports from receiving "
            "providers were collected daily from the address in the rua tag and summed per sending source. A message "
            "counts as passing when SPF or DKIM passes for a domain that matches the From line.", "body"),
          P("Provider values come from each provider's documentation: Google Workspace (knowledge.workspace.google.com, "
            "set-up-spf and set-up-dkim), Zoho Invoice (zoho.com/in/invoice/help/settings/emails.html) and Mailchimp "
            "(mailchimp.com/help/set-up-email-domain-authentication).", "small")]

    doc.build(f, onFirstPage=on_page, onLaterPages=on_page)
    return out


# ---------------------------------------------------------------- XLSX
HEAD_FILL = PatternFill("solid", fgColor="14213D")
FLAG_FILL = PatternFill("solid", fgColor="FFF4DC")
THIN = Border(bottom=Side(style="thin", color="D7DCE4"))
FIXED_TIME = datetime(2026, 10, 26, 12, 0, 0)


def sheet(wb, title, headers, rows, widths, number_formats=None):
    ws = wb.create_sheet(title)
    ws.append([f"{LABEL}. {D['business']}, {D['domain']}. Every name, number and address is invented."])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    c = ws.cell(1, 1)
    c.font, c.fill = Font(bold=True, color="7A5000"), FLAG_FILL
    ws.row_dimensions[1].height = 22
    ws.append(headers)
    for i in range(1, len(headers) + 1):
        h = ws.cell(2, i)
        h.font, h.fill = Font(bold=True, color="FFFFFF"), HEAD_FILL
        h.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=3):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = THIN
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for col, fmt in (number_formats or {}).items():
        for row in ws.iter_rows(min_row=3, min_col=col, max_col=col):
            row[0].number_format = fmt
    ws.freeze_panes = "A3"
    ws.oddHeader.center.text = LABEL
    ws.oddFooter.center.text = f"{LABEL} | {D['domain']} | Page &P of &N"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def make_xlsx():
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.creator = AUTHOR
    wb.properties.title = f"Email security records: {D['domain']} ({LABEL})"
    wb.properties.subject = LABEL
    wb.properties.created = wb.properties.modified = FIXED_TIME
    # General shows 85.4 as 85.4 and 100 as 100, so whole percentages appear without ".0".
    PCT = 'General"%"'

    summary = [
        ["Business", f"{D['business']} (fictional)"], ["Domain", D["domain"]], ["Email provider", D["provider"]],
        ["DNS hosted at", D["dns_host"]], ["First check", LD["audit"]], ["Setup call", LD["setup_call"]],
        ["Enforcement", LD["enforcement"]], ["Report date", LD["report_date"]],
        [f"Your mail passing DMARC since day {T['mailchimp_dkim_day']} (%)", H["legitimate_share_passing_after_fixes"]],
        ["Messages seen", H["messages_seen"]], ["Forged messages spotted", H["forged_spotted"]],
        ["Days monitored", H["days_monitored"]], ["Share of all messages passing DMARC (%)", H["share_passing"]],
        ["Current DMARC policy", "p=quarantine"], ["Recommended next step", "p=reject, after another month of clean reports"],
        ["Note on the share passing", f"Includes the {H['forged_spotted']} forged messages, which are meant to fail, and the "
                                      "days before Zoho Invoice and Mailchimp had their DKIM records."],
        ["Note on forged messages", f"Spotted in the reports. Until day {T['enforcement_day']} the policy was p=none, so they "
                                    f"were only reported; from day {T['enforcement_day']}, providers were asked to send them to spam."],
        ["Note on days", D["notes"]["days"]],
        ["Note on placeholders", D["notes"]["placeholders"]],
    ]
    ws = sheet(wb, "Summary", ["Item", "Value"], summary, [38, 60])
    for r, (label, _) in enumerate(summary, 3):
        if label.endswith("(%)"):
            ws.cell(r, 2).number_format = PCT
    for r in range(3, 3 + len(summary)):
        ws.cell(r, 2).alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    sheet(wb, "Sending services", ["Service", "What it sends", "IP addresses seen", "Authorised", "Messages", "Passed", "Pass rate (%)", "Verdict"],
          [[s["name"], s["role"], ", ".join(s["ips"]), "Yes" if s["authorised"] else "No", s["messages"], s["passed"],
            s["pass_rate"], s["verdict"]] for s in D["sources"]],
          [20, 30, 30, 11, 11, 10, 13, 50], {7: PCT})

    sheet(wb, "DNS changes", ["Record", "Type", "Host", "Old value", "New value", "Date", "Reason", "How to undo"],
          [[c["record"], c["type"], c["host"], c["old"], c["new"], c["date"], c["reason"], c["undo"]] for c in D["dns_changes"]],
          [24, 8, 34, 44, 44, 12, 50, 40])

    sheet(wb, "Checks", ["Check", "Before", "Before, detail", "After", "After, detail"],
          [[c["check"], c["before"], c["before_note"], c["after"], c["after_note"]] for c in D["checks"]],
          [30, 10, 44, 10, 40])

    ids = [s["id"] for s in D["sources"]]
    names = {s["id"]: s["name"] for s in D["sources"]}
    head = ["Day", "Date", "DMARC policy"]
    for i in ids:
        head += [f"{names[i]}: messages", f"{names[i]}: passed"]
    head += ["All messages", "All passed", "Share passing (%)"]
    rows = []
    for d in D["days"]:
        r = [d["day"], d["date"], "p=" + d["policy"]]
        for i in ids:
            r += [d["sources"][i]["messages"], d["sources"][i]["pass"]]
        rows.append(r + [d["messages"], d["pass"], d["share_pass"]])
    rows.append(["Total", "", ""] + [x for i in ids for x in (next(s for s in D["sources"] if s["id"] == i)["messages"],
                                                               next(s for s in D["sources"] if s["id"] == i)["passed"])]
                + [H["messages_seen"], sum(d["pass"] for d in D["days"]), H["share_passing"]])
    ws = sheet(wb, "DMARC daily", head, rows, [7, 12, 15] + [13] * (2 * len(ids)) + [12, 11, 14], {len(head): PCT})
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    ws.freeze_panes = "D3"

    sheet(wb, "Glossary", ["Term", "Meaning"], [[g["term"], g["meaning"]] for g in D["glossary"]], [20, 90])

    buf = io.BytesIO()
    wb.save(buf)
    out = DIR / "records.xlsx"
    # Rewrite the zip with fixed timestamps and a fixed modified date, so reruns match byte for byte.
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == "docProps/core.xml":
                stamp = FIXED_TIME.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + stamp, data)
                data = re.sub(rb"(<dcterms:created[^>]*>)[^<]*", rb"\g<1>" + stamp, data)
            zi = zipfile.ZipInfo(info.filename, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(zi, data)
    return out


if __name__ == "__main__":
    for path in (make_pdf(), make_xlsx()):
        print(f"wrote {path.relative_to(ROOT).as_posix()} ({path.stat().st_size:,} bytes)")
