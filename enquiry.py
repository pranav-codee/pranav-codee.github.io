"""The pre-filled enquiry email, as a mailto link and as Gmail and Outlook compose links.

build.py bakes the generic versions into every [data-enquiry] button group, so they work without
JavaScript. Once the domain checker knows the visitor's domain, assets/site.js rewrites all three
links with it, using its own enquiryMailto, enquiryGmail and enquiryOutlook. Those must produce
exactly what this module produces; tests/site.test.js runs both and compares them.

The web-mail links are there for people with no mail app set up, for whom a mailto link does
nothing at all.
"""
from urllib.parse import quote

ENQUIRY_LINES = ["Domain:", "Email provider (Google Workspace, Microsoft 365, Zoho, other, not sure):",
                 "Services that send email for us (invoicing, newsletters, online store, other):", "Best time for a call:"]
CRLF = "\r\n"  # line breaks in the body are CRLF (RFC 6068); Gmail and Outlook accept %0D%0A too
MAILTO_MAX = 1900  # stays well inside what mail clients and browsers accept
GMAIL = "https://mail.google.com/mail/?view=cm&fs=1"
OUTLOOK = "https://outlook.live.com/mail/0/deeplink/compose"


def enc(s):
    """Percent-encodes exactly as JavaScript's encodeURIComponent does."""
    return quote(s, safe="-_.!~*'()")


def _parts(domain):
    lines = list(ENQUIRY_LINES)
    if domain:
        lines[0] = f"Domain: {domain}"
    subject = f"Email security for {domain}" if domain else "Email security for my business"
    return subject, CRLF.join(lines)


def _mailto(email, subject, body):
    return f"mailto:{email}?subject={enc(subject)}&body={enc(body)}"


def enquiry_parts(email, domain=None):
    """The subject and body. A domain so long that the mailto link would pass MAILTO_MAX is left
    out, so all three links always carry the same subject and body."""
    d = (domain or "").strip()
    subject, body = _parts(d)
    if len(_mailto(email, subject, body)) >= MAILTO_MAX:
        subject, body = _parts("")
    return subject, body


def enquiry_mailto(email, domain=None):
    return _mailto(email, *enquiry_parts(email, domain))


def enquiry_gmail(email, domain=None):
    subject, body = enquiry_parts(email, domain)
    return f"{GMAIL}&to={enc(email)}&su={enc(subject)}&body={enc(body)}"


def enquiry_outlook(email, domain=None):
    subject, body = enquiry_parts(email, domain)
    return f"{OUTLOOK}?to={enc(email)}&subject={enc(subject)}&body={enc(body)}"
