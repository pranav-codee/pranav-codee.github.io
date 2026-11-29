"""Generates security/sample/data.json, the single source for every figure and
record in the sample report. Run: python tools/sample_data.py

The business, its domain and every number are invented. The domain uses the
reserved .example top-level domain, and every IP address comes from the
documentation ranges in RFC 5737 (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24).
The same seed always produces the same file.
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "security" / "sample" / "data.json"

LABEL = "Sample for a fictional business"
SEED = 2999
BUSINESS = "Kumar Spice Traders"
DOMAIN = "kumarspices.example"
RUA = f"mailto:dmarc-reports@{DOMAIN}"

AUDIT = date(2026, 10, 5)          # day 0: the free check
DAY1 = AUDIT + timedelta(days=1)   # the setup call
DAYS = 21
ZOHO_DKIM_DAY = 3                  # Zoho Invoice DKIM record verified
MAILCHIMP_DKIM_DAY = 5             # Mailchimp DKIM records verified
NEWSLETTER_DAYS = (4, 11, 18)      # the weekly newsletter goes out on these days
ENFORCE_DAY = 21                   # DMARC moves to p=quarantine

# Provider values.
# Google Workspace SPF include and DKIM selector "google":
#   https://knowledge.workspace.google.com/admin/security/set-up-spf
#   https://knowledge.workspace.google.com/admin/security/set-up-dkim
# The DKIM key itself is unique to each domain and comes from the Admin console.
GOOGLE_SPF = "v=spf1 include:_spf.google.com ~all"
GOOGLE_DKIM_HOST = "google._domainkey"
GOOGLE_DKIM_VALUE = "v=DKIM1; k=rsa; p=<placeholder: public key from the Google Admin console>"
# Zoho Invoice asks for one DKIM TXT record whose host and value are generated
# for each account (Settings > Emails > Sender Email Preferences):
#   https://www.zoho.com/in/invoice/help/settings/emails.html
ZOHO_DKIM_HOST = "<placeholder: host shown in Zoho Invoice>._domainkey"
ZOHO_DKIM_VALUE = "<placeholder: value shown in Zoho Invoice>"
# Mailchimp asks for two DKIM CNAME records and a DMARC record. Its help pages
# don't publish the CNAME names or targets; the account shows them:
#   https://mailchimp.com/help/set-up-email-domain-authentication/
MC_HOST = "<placeholder: CNAME {n} host shown in Mailchimp>"
MC_VALUE = "<placeholder: CNAME {n} value shown in Mailchimp>"
# The old web host is invented too, on a reserved domain.
STRAY_SPF = "v=spf1 a mx include:spf.oldhost.example ~all"

SOURCES = [
    {"id": "google", "name": "Google Workspace", "role": "Staff mailboxes", "ips": ["192.0.2.17", "192.0.2.45"],
     "authorised": True, "verdict": "Yours. Passing from day 1."},
    {"id": "zoho", "name": "Zoho Invoice", "role": "Invoices and payment reminders", "ips": ["198.51.100.24"],
     "authorised": True, "verdict": f"Yours. Passing since its DKIM record went live on day {ZOHO_DKIM_DAY}."},
    {"id": "mailchimp", "name": "Mailchimp", "role": "Weekly newsletter", "ips": ["198.51.100.140", "198.51.100.141"],
     "authorised": True, "verdict": f"Yours. Passing since its DKIM records went live on day {MAILCHIMP_DKIM_DAY}."},
    {"id": "unknown", "name": "Unknown sender", "role": "Forged mail claiming to be from the business", "ips": ["203.0.113.7", "203.0.113.91"],
     "authorised": False, "verdict": f"Not yours. Every message failed. From day {ENFORCE_DAY}, providers were asked to send it to spam."},
]


def long_date(d):
    return f"{d.day} {d.strftime('%B')} {d.year}"


def day_date(n):
    return DAY1 + timedelta(days=n - 1)


def pct(a, b):
    """A percentage to one decimal place, or a whole number when the decimal is 0, so it shows as 100%, not 100.0%."""
    v = round(100 * a / b, 1) if b else 0
    return int(v) if v == int(v) else v


def daily():
    r = random.Random(SEED)
    pick = lambda lo, hi: lo + int(r.random() * (hi - lo + 1))  # only .random(), stable across Python versions
    out = []
    for n in range(1, DAYS + 1):
        d = day_date(n)
        sunday = d.weekday() == 6
        counts = {
            "google": pick(6, 14) if sunday else pick(52, 84),
            "zoho": 0 if sunday else pick(6, 16),
            "mailchimp": 230 + pick(0, 12) if n in NEWSLETTER_DAYS else 0,
            "unknown": pick(0, 7),
        }
        passing = {
            "google": counts["google"],
            "zoho": counts["zoho"] if n >= ZOHO_DKIM_DAY else 0,
            "mailchimp": counts["mailchimp"] if n >= MAILCHIMP_DKIM_DAY else 0,
            "unknown": 0,
        }
        total, ok = sum(counts.values()), sum(passing.values())
        out.append({"day": n, "date": d.isoformat(), "policy": "quarantine" if n >= ENFORCE_DAY else "none",
                    "messages": total, "pass": ok, "share_pass": pct(ok, total),
                    "sources": {k: {"messages": counts[k], "pass": passing[k]} for k in counts}})
    return out


def main():
    days = daily()
    for s in SOURCES:
        m = sum(d["sources"][s["id"]]["messages"] for d in days)
        p = sum(d["sources"][s["id"]]["pass"] for d in days)
        s.update(messages=m, passed=p, pass_rate=pct(p, m))
    total = sum(d["messages"] for d in days)
    ok = sum(d["pass"] for d in days)
    forged = sum(d["sources"]["unknown"]["messages"] for d in days)
    legit = total - forged
    after = [d for d in days if d["day"] >= MAILCHIMP_DKIM_DAY]
    legit_after = sum(d["messages"] - d["sources"]["unknown"]["messages"] for d in after)
    ok_after = sum(d["pass"] for d in after)

    dmarc_none = f"v=DMARC1; p=none; rua={RUA}"
    dmarc_q = f"v=DMARC1; p=quarantine; rua={RUA}"
    d1, dz, dm, de = (day_date(n).isoformat() for n in (1, ZOHO_DKIM_DAY, MAILCHIMP_DKIM_DAY, ENFORCE_DAY))
    # The aggregate reports covering the last day arrive the day after, so the report is dated then.
    dr = day_date(ENFORCE_DAY + 1).isoformat()

    data = {
        "label": LABEL,
        "note": "Every name, number and address in this file is invented. The domain uses the reserved .example "
                "top-level domain, and IP addresses come from the documentation ranges.",
        "generated_by": "tools/sample_data.py",
        "seed": SEED,
        "business": BUSINESS,
        "domain": DOMAIN,
        "provider": "Google Workspace",
        "dns_host": "The domain registrar's DNS",
        "timeline": {
            "audit": AUDIT.isoformat(), "setup_call": d1, "zoho_dkim": dz, "mailchimp_dkim": dm, "enforcement": de,
            "report_date": dr, "enforcement_day": ENFORCE_DAY, "zoho_dkim_day": ZOHO_DKIM_DAY,
            "mailchimp_dkim_day": MAILCHIMP_DKIM_DAY, "newsletter_days": list(NEWSLETTER_DAYS),
        },
        "notes": {
            "days": f"Days are counted from the setup call: day 1 is {long_date(DAY1)}.",
            "placeholders": "Values in angle brackets are placeholders for values that are unique to each account, such as DKIM keys. A real report shows the exact values.",
        },
        "headline": {
            "messages_seen": total, "share_passing": pct(ok, total), "forged_spotted": forged, "days_monitored": DAYS,
            "legitimate_messages": legit, "legitimate_share_passing_after_fixes": pct(ok_after, legit_after),
        },
        "sources": SOURCES,
        "days": days,
        "records_before": [
            {"type": "TXT", "host": "@", "value": GOOGLE_SPF, "state": "Correct on its own"},
            {"type": "TXT", "host": "@", "value": STRAY_SPF, "state": "Stray second SPF record, left by the old web host"},
            {"type": "TXT", "host": GOOGLE_DKIM_HOST, "value": "(none)", "state": "Missing: DKIM off"},
            {"type": "TXT", "host": "_dmarc", "value": "(none)", "state": "Missing"},
        ],
        "records_after": [
            {"type": "TXT", "host": "@", "value": GOOGLE_SPF, "state": "The only SPF record"},
            {"type": "TXT", "host": GOOGLE_DKIM_HOST, "value": GOOGLE_DKIM_VALUE, "state": "Google Workspace DKIM"},
            {"type": "TXT", "host": ZOHO_DKIM_HOST, "value": ZOHO_DKIM_VALUE, "state": "Zoho Invoice DKIM"},
            {"type": "CNAME", "host": MC_HOST.format(n=1), "value": MC_VALUE.format(n=1), "state": "Mailchimp DKIM"},
            {"type": "CNAME", "host": MC_HOST.format(n=2), "value": MC_VALUE.format(n=2), "state": "Mailchimp DKIM"},
            {"type": "TXT", "host": "_dmarc", "value": dmarc_q, "state": f"Enforcing since day {ENFORCE_DAY}"},
        ],
        "dmarc_steps": [
            {"day": 1, "date": d1, "value": dmarc_none, "meaning": "Monitoring only. Reports arrive daily and nothing is blocked."},
            {"day": ENFORCE_DAY, "date": de, "value": dmarc_q, "meaning": "Mail providers are asked to send mail that fails to spam."},
            {"day": None, "date": None, "value": f"v=DMARC1; p=reject; rua={RUA}",
             "meaning": "Recommended after a further month of clean reports. Mail providers are asked to refuse mail that fails."},
        ],
        "dns_changes": [
            {"record": "SPF", "type": "TXT", "host": "@", "old": GOOGLE_SPF + "\n" + STRAY_SPF, "new": GOOGLE_SPF, "date": d1,
             "reason": "A domain may publish only one SPF record. With two, SPF failed for every message. The old web host no longer sends mail, so its entry was dropped.",
             "undo": "Add the stray record back as a second TXT record on @ (not advised)."},
            {"record": "DKIM, Google Workspace", "type": "TXT", "host": GOOGLE_DKIM_HOST, "old": "(none)", "new": GOOGLE_DKIM_VALUE, "date": d1,
             "reason": "Signs every message sent from staff mailboxes, so providers can confirm it came from the business.",
             "undo": "Turn off DKIM signing in the Google Admin console, then delete the record."},
            {"record": "DKIM, Zoho Invoice", "type": "TXT", "host": ZOHO_DKIM_HOST, "old": "(none)", "new": ZOHO_DKIM_VALUE, "date": dz,
             "reason": "Lets Zoho Invoice sign invoices with the business's domain.",
             "undo": "Delete the record and turn off domain authentication in Zoho Invoice."},
            {"record": "DKIM, Mailchimp (1 of 2)", "type": "CNAME", "host": MC_HOST.format(n=1), "old": "(none)", "new": MC_VALUE.format(n=1), "date": dm,
             "reason": "Lets Mailchimp sign the newsletter with the business's domain.",
             "undo": "Delete the record and remove the domain's authentication in Mailchimp."},
            {"record": "DKIM, Mailchimp (2 of 2)", "type": "CNAME", "host": MC_HOST.format(n=2), "old": "(none)", "new": MC_VALUE.format(n=2), "date": dm,
             "reason": "Second Mailchimp signing key.",
             "undo": "Delete the record and remove the domain's authentication in Mailchimp."},
            {"record": "DMARC", "type": "TXT", "host": "_dmarc", "old": "(none)", "new": dmarc_none, "date": d1,
             "reason": "Starts daily reports on who sends mail as the domain, without blocking anything.",
             "undo": "Delete the record."},
            {"record": "DMARC policy", "type": "TXT", "host": "_dmarc", "old": dmarc_none, "new": dmarc_q, "date": de,
             "reason": "Three weeks of reports showed every real sender passing, so providers are now asked to send failing mail to spam.",
             "undo": "Change p=quarantine back to p=none."},
        ],
        "checks": [
            {"check": "SPF", "before": "Fail", "before_note": "Two SPF records, so SPF failed for every message",
             "after": "Pass", "after_note": "One record, well within SPF's limit of 10 DNS lookups"},
            {"check": "DKIM, Google Workspace", "before": "Fail", "before_note": "Not switched on",
             "after": "Pass", "after_note": "Signing with the default selector, google"},
            {"check": "DKIM, Zoho Invoice", "before": "Fail", "before_note": "Not set up",
             "after": "Pass", "after_note": f"Verified on day {ZOHO_DKIM_DAY}"},
            {"check": "DKIM, Mailchimp", "before": "Fail", "before_note": "Not set up",
             "after": "Pass", "after_note": f"Verified on day {MAILCHIMP_DKIM_DAY}"},
            {"check": "DMARC record", "before": "Fail", "before_note": "No record",
             "after": "Pass", "after_note": "p=quarantine, with daily reports"},
            {"check": "Real senders passing DMARC", "before": "Unknown", "before_note": "No reports without a DMARC record",
             "after": "Pass", "after_note": "All three services, from day 5"},
        ],
        "findings": [
            {"id": 1, "severity": "High", "finding": "Two SPF records on the domain",
             "impact": "SPF failed for every message, including real invoices and staff email.", "status": "Fixed on day 1"},
            {"id": 2, "severity": "High", "finding": "No DMARC record",
             "impact": "Nothing told providers what to do with forged mail, and nobody could see who was sending as the domain.",
             "status": "Fixed on day 1, enforcing from day 21"},
            {"id": 3, "severity": "Medium", "finding": "DKIM never switched on in Google Workspace",
             "impact": "Staff email carried no signature for the domain, so it relied on SPF alone, which was failing.",
             "status": "Fixed on day 1"},
            {"id": 4, "severity": "Medium", "finding": "Zoho Invoice sending as the domain without a DKIM record",
             "impact": "Invoices failed authentication and were more likely to land in spam.",
             "status": f"Fixed on day {ZOHO_DKIM_DAY}"},
            {"id": 5, "severity": "Medium", "finding": "Mailchimp sending as the domain without DKIM records",
             "impact": "The newsletter failed authentication and was more likely to land in spam.",
             "status": f"Fixed on day {MAILCHIMP_DKIM_DAY}"},
            {"id": 6, "severity": "Low", "finding": "An unused entry for the old web host",
             "impact": "It allowed a server the business no longer uses to send as the domain.", "status": "Removed on day 1"},
        ],
        "owner_tasks": [
            "Tell me before you start using any new tool that sends email as your domain, such as a booking system, an online store or a new invoicing service. It needs its own DKIM record, or its mail is more likely to land in spam.",
            "Do not delete the SPF, DKIM or DMARC records. If your web host or DNS provider changes, copy them across before switching.",
            "If you change email provider, tell me first, so the records can be updated on the same day.",
            f"Keep the dmarc-reports@{DOMAIN} mailbox. The daily reports arrive there, and they are how forged mail and missing senders get spotted.",
            "If a customer says your mail went to spam, forward me the message with its headers.",
        ],
        "glossary": [
            ("DNS", "The internet's public address book. Your domain's records live there, and anyone can read them."),
            ("SPF", "A record listing the servers allowed to send email for your domain."),
            ("DKIM", "A signature added to each message, checked against a public key in your DNS. It shows the message came from you and wasn't changed."),
            ("DMARC", "Your instruction to mail providers about mail that fails SPF and DKIM, plus a request for daily reports."),
            ("Alignment", "DMARC passes only when the domain that passed SPF or DKIM matches the domain in the From line."),
            ("p=none", "DMARC in monitoring mode. Nothing is blocked; reports are collected."),
            ("p=quarantine", "Mail providers are asked to treat mail that fails DMARC as suspicious, for example by putting it in the spam folder."),
            ("p=reject", "Mail providers are asked to refuse mail that fails DMARC."),
            ("Aggregate report", "A daily summary from a mail provider: which servers sent mail as your domain, how many messages, and whether they passed."),
            ("Selector", "The name under which a DKIM key is published, such as google in google._domainkey."),
            ("SPF lookup limit", "An SPF record may use at most 10 terms that need a DNS lookup, such as include, a and mx (RFC 7208, section 4.6.4). A record that needs more fails with an error."),
            ("Forged mail", "Email that puts your address in the From line without your permission. Sending it needs no access to your accounts, because anyone can type any From address. This is the problem DMARC was made for."),
            ("Placeholder", "In this sample, a value in angle brackets, such as <placeholder: value shown in Zoho Invoice>, stands in for a value that is unique to each account. A real report shows the exact value."),
        ],
    }
    data["glossary"] = [{"term": t, "meaning": m} for t, m in data["glossary"]]
    data["long_dates"] = {k: long_date(date.fromisoformat(v)) for k, v in data["timeline"].items() if isinstance(v, str)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    h = data["headline"]
    print(f"wrote {OUT.relative_to(ROOT)}: {h['messages_seen']} messages, {h['share_passing']}% passing, "
          f"{h['forged_spotted']} forged, {h['days_monitored']} days")


if __name__ == "__main__":
    main()
