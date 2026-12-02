"""Consistency tests for the sample report. Run: python -m unittest discover -s tests -p "test_*.py"

The PDF, the spreadsheet and the dashboard are all generated from
security/sample/data.json. These tests check that they still agree with it, that
every file carries the fictional-business label, and that the sample never
contains a real IP address.
"""
import ipaddress
import json
import re
import unittest
from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "security" / "sample"
LABEL = "Sample for a fictional business"
DOC_RANGES = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")

DATA = json.loads((DIR / "data.json").read_text(encoding="utf-8"))
H = DATA["headline"]
PDF = PdfReader(DIR / "report.pdf")
PDF_PAGES = [re.sub(r"\s+", " ", p.extract_text()) for p in PDF.pages]
PDF_TEXT = " ".join(PDF_PAGES)
XLSX = load_workbook(DIR / "records.xlsx")  # values only: the workbook has no formulas
DASH = (DIR / "dashboard" / "index.html").read_text(encoding="utf-8")
INDEX = (DIR / "index.html").read_text(encoding="utf-8")

YOUR_MAIL = f"Your mail passing DMARC since day {DATA['timeline']['mailchimp_dkim_day']}"
# The headline figures, in order. The owner's own figure comes first; the overall share,
# which includes forged mail, appears in the tables but is not a headline figure.
FIGURES = {
    YOUR_MAIL: f"{H['legitimate_share_passing_after_fixes']}%",
    "Messages seen": f"{H['messages_seen']:,}",
    "Forged messages spotted": f"{H['forged_spotted']:,}",
    "Days monitored": f"{H['days_monitored']}",
}


def sheet_rows(name):
    return [r for r in XLSX[name].iter_rows(min_row=3, values_only=True)]


class DataIsConsistent(unittest.TestCase):
    def test_21_days_with_enforcement_on_day_21(self):
        days = DATA["days"]
        self.assertEqual([d["day"] for d in days], list(range(1, 22)))
        self.assertEqual(H["days_monitored"], 21)
        self.assertEqual(DATA["timeline"]["enforcement_day"], 21)
        self.assertEqual([d["policy"] for d in days], ["none"] * 20 + ["quarantine"])

    def test_totals_add_up(self):
        days = DATA["days"]
        for d in days:
            self.assertEqual(d["messages"], sum(s["messages"] for s in d["sources"].values()))
            self.assertEqual(d["pass"], sum(s["pass"] for s in d["sources"].values()))
            self.assertLessEqual(d["pass"], d["messages"])
        self.assertEqual(H["messages_seen"], sum(d["messages"] for d in days))
        self.assertEqual(H["forged_spotted"], sum(d["sources"]["unknown"]["messages"] for d in days))
        self.assertAlmostEqual(H["share_passing"], round(100 * sum(d["pass"] for d in days) / H["messages_seen"], 1))
        for s in DATA["sources"]:
            self.assertEqual(s["messages"], sum(d["sources"][s["id"]]["messages"] for d in days))

    def test_pass_rates_rise_after_the_fix_and_forgeries_always_fail(self):
        days, t = DATA["days"], DATA["timeline"]
        legit = lambda d: (d["pass"], d["messages"] - d["sources"]["unknown"]["messages"])
        before = [legit(d) for d in days if d["day"] < t["mailchimp_dkim_day"]]
        after = [legit(d) for d in days if d["day"] >= t["mailchimp_dkim_day"]]
        rate = lambda xs: sum(p for p, _ in xs) / sum(n for _, n in xs)
        self.assertLess(rate(before), rate(after))
        self.assertEqual(rate(after), 1.0)
        self.assertTrue(all(d["sources"]["unknown"]["pass"] == 0 for d in days))
        self.assertGreater(H["forged_spotted"], 0)


class FiguresMatchEverywhere(unittest.TestCase):
    def test_pdf(self):
        self.assertTrue(4 <= len(PDF.pages) <= 6, f"{len(PDF.pages)} pages")
        for label, value in FIGURES.items():
            self.assertIn(f"{label} {value}", PDF_TEXT, label)
        for s in DATA["sources"]:
            self.assertIn(f"{s['messages']:,} {s['pass_rate']}%", PDF_TEXT, s["name"])

    def test_xlsx_summary(self):
        summary = {r[0]: r[1] for r in sheet_rows("Summary")}
        self.assertEqual(summary["Messages seen"], H["messages_seen"])
        self.assertEqual(summary[YOUR_MAIL + " (%)"], H["legitimate_share_passing_after_fixes"])
        self.assertEqual(summary["Share of all messages passing DMARC (%)"], H["share_passing"])
        self.assertEqual(summary["Forged messages spotted"], H["forged_spotted"])
        self.assertEqual(summary["Report date"], DATA["long_dates"]["report_date"])
        self.assertEqual(summary["Days monitored"], H["days_monitored"])

    def test_xlsx_daily_matches_data_json(self):
        rows = sheet_rows("DMARC daily")
        days, total = rows[:-1], rows[-1]
        self.assertEqual(len(days), len(DATA["days"]))
        for row, d in zip(days, DATA["days"]):
            self.assertEqual(row[0], d["day"])
            self.assertEqual(row[1], d["date"])
            self.assertEqual(row[-3:], (d["messages"], d["pass"], d["share_pass"]))
        self.assertEqual(total[0], "Total")
        self.assertEqual(total[-3], H["messages_seen"])
        self.assertEqual(total[-1], H["share_passing"])

    def test_xlsx_sheets_and_no_formulas(self):
        self.assertEqual(XLSX.sheetnames, ["Summary", "Sending services", "DNS changes", "Checks", "DMARC daily", "Glossary"])
        for ws in XLSX.worksheets:
            self.assertIsNotNone(ws.freeze_panes, ws.title)
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    self.assertFalse(isinstance(v, str) and v.startswith("="), f"{ws.title}: formula {v}")

    def test_dashboard(self):
        for label, value in FIGURES.items():
            self.assertRegex(DASH, rf"<dt>{re.escape(label)}</dt><dd>{re.escape(value)}</dd>", label)
        dts = re.findall(r"<dt>(.*?)</dt>", DASH)
        self.assertEqual(dts, list(FIGURES), "headline figures and their order")
        self.assertIn(f'<td class="num">{H["messages_seen"]:,}</td><td class="num">{H["share_passing"]}%</td>', DASH)
        for s in DATA["sources"]:
            self.assertIn(f'<td class="num">{s["messages"]:,}</td><td class="num">{s["pass_rate"]}%</td>', DASH, s["name"])
        # The chart comes in a wide and a tall layout. Each has one point per day, and both carry
        # exactly the same figures: the per-day tooltips and the line's point order match the data.
        charts = re.findall(r'<svg class="chart v-(wide|tall)".*?</svg>', DASH, re.S)
        self.assertEqual(charts, ["wide", "tall"])
        bodies = re.findall(r'<svg class="chart v-(?:wide|tall)".*?</svg>', DASH, re.S)
        tips = [re.findall(r'<g class="pt"><title>(.*?)</title>', b) for b in bodies]
        for t in tips:
            self.assertEqual(len(t), len(DATA["days"]))
            self.assertEqual([int(re.match(r"Day (\d+),", x).group(1)) for x in t], [d["day"] for d in DATA["days"]])
            for x, d in zip(t, DATA["days"]):
                self.assertIn(f': {d["share_pass"]}% passed ({d["pass"]} of {d["messages"]} messages', x)
        self.assertEqual(tips[0], tips[1])
        self.assertEqual(len(re.findall(r'<polyline points="[^"]+" class="series"/>', DASH)), 2)


class EveryFileIsLabelled(unittest.TestCase):
    def test_every_pdf_page(self):
        for i, text in enumerate(PDF_PAGES, 1):
            self.assertIn(LABEL, text, f"page {i}")

    def test_every_sheet(self):
        for ws in XLSX.worksheets:
            self.assertIn(LABEL, str(ws["A1"].value), ws.title)
            self.assertIn(LABEL, ws.oddHeader.center.text or "", ws.title)

    def test_data_and_pages(self):
        self.assertEqual(DATA["label"], LABEL)
        self.assertIn(LABEL, DASH)
        self.assertIn(LABEL, INDEX)
        self.assertIn(LABEL, PDF.metadata.subject)


class NothingReal(unittest.TestCase):
    def texts(self):
        yield "data.json", (DIR / "data.json").read_text(encoding="utf-8")
        yield "report.pdf", PDF_TEXT
        main = lambda html: html[html.index("<main"):html.index("</main>")]  # the sample itself, not the site's header
        yield "dashboard/index.html", main(DASH)
        yield "index.html", main(INDEX)
        for ws in XLSX.worksheets:
            yield "records.xlsx/" + ws.title, " ".join(str(v) for r in ws.iter_rows(values_only=True) for v in r if v is not None)

    def test_ip_addresses_are_documentation_ranges(self):
        seen = 0
        for name, text in self.texts():
            for ip in IPV4.findall(text):
                seen += 1
                self.assertTrue(any(ipaddress.ip_address(ip) in n for n in DOC_RANGES), f"{name}: {ip}")
        self.assertGreater(seen, 0)

    def test_domain_is_reserved(self):
        self.assertTrue(DATA["domain"].endswith(".example"))
        # Providers and tools may be named; gmail.com is the enquiry address on the overview page, and
        # mail.google.com and outlook.live.com are the web-mail links under its enquiry button.
        for name, text in self.texts():
            for host in re.findall(r"[a-z0-9.-]+\.(?:com|in|net|org)\b", text):
                self.assertTrue(host.endswith(("google.com", "zoho.com", "mailchimp.com", "gmail.com", "outlook.live.com")),
                                f"{name}: unexpected real domain {host}")



class Wording(unittest.TestCase):
    def test_no_caught_and_report_date_after_enforcement(self):
        for name, text in (("pdf", PDF_TEXT), ("dashboard", DASH), ("index", INDEX)):
            self.assertNotIn("caught", text.lower(), name)
        self.assertEqual(date.fromisoformat(DATA["timeline"]["report_date"]),
                         date.fromisoformat(DATA["timeline"]["enforcement"]) + timedelta(days=1))
        self.assertIn(f"Report date {DATA['long_dates']['report_date']}", PDF_TEXT)

    def test_whole_percentages_have_no_decimal(self):
        for name, text in (("pdf", PDF_TEXT), ("dashboard", DASH), ("index", INDEX)):
            self.assertIsNone(re.search(r"\d\.0%", text), name)
        for ws in XLSX.worksheets:
            for row in ws.iter_rows(min_row=3):
                for c in row:
                    if isinstance(c.value, float):
                        self.assertNotEqual(c.value, int(c.value), f"{ws.title}!{c.coordinate} is a whole float")
                    if "%" in c.number_format:
                        self.assertEqual(c.number_format, 'General"%"', f"{ws.title}!{c.coordinate}")


if __name__ == "__main__":
    unittest.main()
