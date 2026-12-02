// Unit tests for assets/site.js. Run: node --test tests/
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("../assets/site.js");


// ---------------------------------------------------------------- input handling
test("normalizeDomain accepts what people actually paste", () => {
  const ok = {
    "example.com": "example.com", "  Example.COM  ": "example.com", "www.example.com": "example.com",
    "https://www.example.com/contact?x=1#top": "example.com", "http://shop.example.co.in:8080/": "shop.example.co.in",
    "owner@example.in": "example.in", "mailto:owner@example.in": "example.in", "example.com.": "example.com",
    "münchen.de": "xn--mnchen-3ya.de", "उदाहरण.भारत": "xn--p1b6ci4b4b3a.xn--h2brj9c", "www.com": "www.com", "x.co": "x.co",
  };
  for (const [input, want] of Object.entries(ok)) assert.equal(S.normalizeDomain(input), want, input);
  for (const bad of ["", "   ", null, undefined, "localhost", "my business.com", "192.168.1.1", "[::1]", "http://10.0.0.1/",
    "example", "-bad.com", "bad-.com", "co.in", "a".repeat(64) + ".com", "x".repeat(301), "exa_mple.com", "example.c"])
    assert.equal(S.normalizeDomain(bad), null, String(bad));
});

test("orgDomain finds the domain a subdomain inherits DMARC from", () => {
  assert.equal(S.orgDomain("example.com"), "example.com");
  assert.equal(S.orgDomain("mail.example.com"), "example.com");
  assert.equal(S.orgDomain("shop.example.co.in"), "example.co.in");
  assert.equal(S.orgDomain("example.co.in"), "example.co.in");
  assert.equal(S.orgDomain("a.b.example.co.uk"), "example.co.uk");
});

test("cleanTxt joins split TXT strings", () => {
  assert.equal(S.cleanTxt('"v=spf1 include:_spf.google.com" " ~all"'), "v=spf1 include:_spf.google.com ~all");
  assert.equal(S.cleanTxt("v=spf1 -all"), "v=spf1 -all");
});

// ---------------------------------------------------------------- analysis
const A = (txt, mx, dmarc, extra = {}) => ({ domain: "example.com", org: "example.com",
  txt: { status: 0, answers: txt }, mx: { status: 0, answers: mx }, dmarc: { status: dmarc.length ? 0 : 3, answers: dmarc },
  gk: { status: 3, answers: [] }, mk: { status: 3, answers: [] }, ...extra });
const states = (r) => Object.fromEntries(S.analyze(r).checks.map((c) => [c.what, c.state]));
const GMX = ["1 smtp.google.com."];

test("a fully configured Google Workspace domain passes", () => {
  const r = A(["v=spf1 include:_spf.google.com -all"], GMX, ["v=DMARC1; p=reject; rua=mailto:d@example.com"],
    { gk: { status: 0, answers: ["v=DKIM1; k=rsa; p=MIIB"] } });
  assert.deepEqual(states(r), { Mail: "info", SPF: "pass", DMARC: "pass", DKIM: "pass" });
  assert.equal(S.analyze(r).verdict, "Well protected.");
});

test("nothing configured: SPF and DMARC fail, DKIM is weak", () => {
  const a = S.analyze(A([], GMX, []));
  assert.deepEqual(states(A([], GMX, [])), { Mail: "info", SPF: "fail", DMARC: "fail", DKIM: "warn" });
  assert.equal(a.verdict, "2 problems to fix.");
  assert.ok(a.help);
});

test("SPF edge cases", () => {
  assert.equal(states(A(["v=spf1 a -all", "v=spf1 mx ~all"], GMX, []))["SPF"], "fail");
  assert.equal(states(A(["v=spf1 +all"], GMX, []))["SPF"], "fail");
  assert.equal(states(A(["v=spf1 a all"], GMX, []))["SPF"], "fail");
  assert.equal(states(A(["v=spf1 a ?all"], GMX, []))["SPF"], "warn");
  assert.equal(states(A(["v=spf1 include:mall.example.com"], GMX, []))["SPF"], "warn");
  assert.equal(states(A(["v=spf1 redirect=_spf.example.com"], GMX, []))["SPF"], "pass");
  assert.equal(states(A(["v=spf1 include:_spf.google.com ~ALL"], GMX, []))["SPF"], "pass");
  assert.equal(states(A(["google-site-verification=abc", "v=spf1 -all"], [], []))["SPF"], "pass");
  assert.equal(states(A(["v=spf10 -all"], GMX, []))["SPF"], "fail", "v=spf10 is not an SPF record");
});

test("DMARC edge cases", () => {
  assert.equal(states(A([], GMX, ["v=DMARC1; p=none"]))["DMARC"], "warn");
  assert.equal(states(A([], GMX, ["v=DMARC1; p=quarantine; pct=100"]))["DMARC"], "pass");
  assert.equal(states(A([], GMX, ["v=DMARC1;p=reject"]))["DMARC"], "pass");
  assert.equal(states(A([], GMX, ["v=DMARC1; sp=reject"]))["DMARC"], "warn", "sp= is not p=");
  assert.equal(states(A([], GMX, ["v=DMARC1; p=reject", "v=DMARC1; p=none"]))["DMARC"], "fail");
});

test("a subdomain inherits its parent's DMARC policy, preferring sp=", () => {
  const sub = (org) => A([], GMX, [], { domain: "mail.example.com", org: "example.com", orgDmarc: org });
  assert.equal(states(sub({ status: 0, answers: ["v=DMARC1; p=reject"] }))["DMARC"], "pass");
  assert.equal(states(sub({ status: 0, answers: ["v=DMARC1; p=reject; sp=none"] }))["DMARC"], "warn");
  assert.equal(states(sub({ status: 0, answers: ["v=DMARC1; p=none; sp=quarantine"] }))["DMARC"], "pass");
  assert.equal(states(sub({ status: 3, answers: [] }))["DMARC"], "fail");
  assert.equal(states(sub({ error: new S.DnsError("network") }))["DMARC"], "unknown");
});

test("domains that send no mail", () => {
  assert.equal(states(A(["v=spf1 -all"], ["0 ."], ["v=DMARC1; p=reject"]))["SPF"], "pass");
  const s = states(A([], [], []));
  assert.equal(s.DKIM, undefined, "no DKIM line when there is no mail");
  assert.match(S.analyze(A([], [], [])).checks.find((c) => c.what === "SPF").text, /-all/);
});

test("a failed lookup is reported as no answer, never as a missing record", () => {
  const err = { error: new S.DnsError("timeout") };
  const r = A(["v=spf1 -all"], GMX, ["v=DMARC1; p=reject"], { txt: err, gk: err });
  const s = states(r);
  assert.equal(s.SPF, "unknown");
  assert.equal(s.DKIM, "unknown");
  assert.equal(s.DMARC, "pass");
  assert.match(S.analyze(r).verdict, /no answer/);
});

test("outcome: every core lookup failing is an error; NXDOMAIN is a missing domain", () => {
  const e = (kind, code) => ({ error: new S.DnsError(kind, code) });
  assert.equal(S.outcome({ txt: e("network"), mx: e("timeout"), dmarc: e("network") }).error.kind, "timeout");
  assert.equal(S.outcome({ txt: e("rcode", 2), mx: e("network"), dmarc: e("network") }).error.code, 2);
  assert.ok(S.outcome({ txt: { status: 3, answers: [] }, mx: { status: 3, answers: [] }, dmarc: { status: 3, answers: [] } }).missing);
  assert.ok(S.outcome(A([], GMX, [])).report);
});

test("error messages say what happened", () => {
  assert.match(S.failMsg(new S.DnsError("rcode", 2), "example.com"), /SERVFAIL/);
  assert.match(S.failMsg(new S.DnsError("timeout"), "example.com"), /6 seconds/);
  assert.match(S.failMsg(new S.DnsError("network"), "example.com"), /dns\.google/);
});

// ---------------------------------------------------------------- resolver failover, against a fake network
function fakeNet(behaviour) {
  const calls = [];
  global.fetch = (url, opts) => {
    const who = url.startsWith("https://dns.google/") ? "google" : "cloudflare";
    calls.push(who);
    const b = behaviour[who];
    return new Promise((resolve, reject) => {
      const t = setTimeout(() => {
        if (b.down) return reject(new TypeError("Failed to fetch"));
        if (b.http) return resolve({ ok: false, status: b.http, json: async () => ({}) });
        if (b.junk) return resolve({ ok: true, status: 200, json: async () => { throw new SyntaxError("bad json"); } });
        resolve({ ok: true, status: 200, json: async () => ({ Status: b.rcode ?? 0, Answer: [{ type: 16, data: who }] }) });
      }, b.delay ?? 1);
      opts.signal.addEventListener("abort", () => { clearTimeout(t); reject(new DOMException("aborted", "AbortError")); });
    });
  };
  return calls;
}
const ask = () => S.q("example.com", "TXT");

test("either resolver alone is enough", async () => {
  fakeNet({ google: { down: true }, cloudflare: {} });
  assert.deepEqual((await ask()).answers, ["cloudflare"]);
  fakeNet({ google: {}, cloudflare: { down: true } });
  assert.deepEqual((await ask()).answers, ["google"]);
  fakeNet({ google: { http: 503 }, cloudflare: {} });
  assert.deepEqual((await ask()).answers, ["cloudflare"]);
  fakeNet({ google: { junk: true }, cloudflare: {} });
  assert.deepEqual((await ask()).answers, ["cloudflare"]);
});

test("the faster resolver wins", async () => {
  fakeNet({ google: { delay: 200 }, cloudflare: { delay: 5 } });
  assert.deepEqual((await ask()).answers, ["cloudflare"]);
});

test("a SERVFAIL from one resolver loses to a good answer from the other", async () => {
  fakeNet({ google: { rcode: 2 }, cloudflare: { delay: 30 } });
  assert.deepEqual((await ask()).answers, ["cloudflare"]);
});

test("both failing gives the most useful error", async () => {
  fakeNet({ google: { rcode: 2 }, cloudflare: { down: true } });
  await assert.rejects(ask(), (e) => e.kind === "rcode" && e.code === 2);
  fakeNet({ google: { down: true }, cloudflare: { http: 500 } });
  await assert.rejects(ask(), (e) => e.kind === "network");
});

test("a hung network times out instead of spinning forever", async () => {
  const before = S.CFG.timeoutMs;
  S.CFG.timeoutMs = 50;
  try {
    fakeNet({ google: { delay: 5000 }, cloudflare: { delay: 5000 } });
    const t0 = Date.now();
    await assert.rejects(ask(), (e) => e.kind === "timeout");
    assert.ok(Date.now() - t0 < 1000);
  } finally { S.CFG.timeoutMs = before; }
});

test("lookup reports per record, so one bad record doesn't sink the report", async () => {
  global.fetch = (url, opts) => {
    const name = new URL(url).searchParams.get("name");
    if (name.startsWith("_dmarc.")) return Promise.reject(new TypeError("Failed to fetch"));
    const type = new URL(url).searchParams.get("type");
    const data = type === "MX" ? "1 smtp.google.com." : "v=spf1 include:_spf.google.com ~all";
    return Promise.resolve({ ok: true, json: async () => ({ Status: 0, Answer: [{ type: { TXT: 16, MX: 15, CNAME: 5 }[type], data }] }) });
  };
  const r = await S.lookup("example.com");
  assert.ok(r.dmarc.error);
  const s = Object.fromEntries(S.analyze(r).checks.map((c) => [c.what, c.state]));
  assert.equal(s.SPF, "pass");
  assert.equal(s.DMARC, "unknown");
});

// ---------------------------------------------------------------- enquiry email
const parseMailto = (u) => {
  const m = u.match(/^mailto:([^?]+)\?subject=([^&]*)&body=([^&]*)$/);
  assert.ok(m, "mailto has the shape mailto:to?subject=..&body=..: " + u);
  return { to: m[1], subject: decodeURIComponent(m[2]), body: decodeURIComponent(m[3]) };
};
const ME = "owner@example.com";

test("enquiryMailto without a domain asks about 'my business'", () => {
  for (const d of [undefined, null, "", "   "]) {
    const m = parseMailto(S.enquiryMailto(ME, d));
    assert.equal(m.to, ME);
    assert.equal(m.subject, "Email security for my business");
    assert.deepEqual(m.body.split("\r\n"), [
      "Domain:",
      "Email provider (Google Workspace, Microsoft 365, Zoho, other, not sure):",
      "Services that send email for us (invoicing, newsletters, online store, other):",
      "Best time for a call:",
    ]);
  }
});

test("enquiryMailto with a domain puts it in the subject and the Domain line", () => {
  const m = parseMailto(S.enquiryMailto(ME, "kumarspices.example"));
  assert.equal(m.subject, "Email security for kumarspices.example");
  assert.equal(m.body.split("\r\n")[0], "Domain: kumarspices.example");
  assert.equal(m.body.split("\r\n").length, 4);
});

test("enquiryMailto encodes every character that could break the URL", () => {
  const nasty = "a&b?c=d#e+f%g h/उदाहरण.भारत";
  const u = S.enquiryMailto(ME, nasty);
  const query = u.slice(u.indexOf("?") + 1);
  assert.equal(query.split("&").length, 2, "only the separator between subject and body is a raw &");
  assert.ok(!/[#?\s+]/.test(query.replace(/^subject=/, "")), "no raw #, ?, + or spaces");
  assert.ok(/%0D%0A/.test(u), "line breaks are CRLF, percent-encoded");
  const m = parseMailto(u);
  assert.equal(m.subject, "Email security for " + nasty);
  assert.equal(m.body.split("\r\n")[0], "Domain: " + nasty);
});

test("enquiryMailto stays under the length cap, dropping the domain if it must", () => {
  assert.ok(S.enquiryMailto(ME).length < S.MAILTO_MAX);
  assert.ok(S.enquiryMailto(ME, "a".repeat(63) + ".example").length < S.MAILTO_MAX);
  const huge = S.enquiryMailto(ME, "ü".repeat(400) + ".example");
  assert.ok(huge.length < S.MAILTO_MAX);
  assert.equal(huge, S.enquiryMailto(ME), "falls back to the generic email");
});

test("the link build.py bakes into the page matches enquiryMailto exactly", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  for (const file of ["security/index.html", "security/sample/index.html"]) {
    const html = fs.readFileSync(path.join(__dirname, "..", file), "utf8");
    const email = html.match(/data-email="([^"]+)"/)[1];
    const hrefs = [...html.matchAll(/<a class="btn" href="([^"]+)" data-enquiry>/g)].map((m) => m[1].replace(/&amp;/g, "&"));
    assert.ok(hrefs.length >= 1, file + " has an enquiry button");
    for (const h of hrefs) assert.equal(h, S.enquiryMailto(email), file);
    // and the Gmail and Outlook links under each button match enquiryGmail and enquiryOutlook
    const web = (kind) => [...html.matchAll(new RegExp(`<a href="([^"]+)" data-enquiry-web="${kind}"`, "g"))].map((m) => m[1].replace(/&amp;/g, "&"));
    assert.deepEqual(web("gmail"), hrefs.map(() => S.enquiryGmail(email)), file);
    assert.deepEqual(web("outlook"), hrefs.map(() => S.enquiryOutlook(email)), file);
  }
});

// The same domains through enquiry.py, which build.py uses, and through site.js, which rewrites the
// links once the checker knows the domain: every URL must match character for character.
const ENQUIRY_CASES = [null, "kumarspices.example", "münchen-bäckerei.de", "उदाहरण.भारत",
  "a&b?c=d#e+f%g h/x.example", "ü".repeat(400) + ".example"];

// [mailto, Gmail, Outlook] for each case, as enquiry.py builds them.
function enquiryFromPython(cases) {
  const { spawnSync } = require("node:child_process");
  const path = require("node:path");
  const py = `import json, sys
from enquiry import enquiry_mailto, enquiry_gmail, enquiry_outlook
email, cases = json.loads(sys.stdin.read())
print(json.dumps([[f(email, d) for f in (enquiry_mailto, enquiry_gmail, enquiry_outlook)] for d in cases]))`;
  const r = spawnSync(process.env.PYTHON || "python", ["-c", py], {
    cwd: path.join(__dirname, ".."), input: JSON.stringify([ME, cases]), encoding: "utf8",
    env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" },
  });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
}

test("enquiry.py and site.js build identical mailto, Gmail and Outlook URLs", () => {
  const fromPy = enquiryFromPython(ENQUIRY_CASES);
  ENQUIRY_CASES.forEach((d, i) => {
    assert.deepEqual(fromPy[i], [S.enquiryMailto(ME, d), S.enquiryGmail(ME, d), S.enquiryOutlook(ME, d)], String(d));
  });
});

test("the Gmail and Outlook links are compose URLs with the mailto's subject and body", () => {
  for (const d of ENQUIRY_CASES) {
    const m = parseMailto(S.enquiryMailto(ME, d));
    const g = new URL(S.enquiryGmail(ME, d));
    const o = new URL(S.enquiryOutlook(ME, d));
    assert.equal(g.origin + g.pathname, "https://mail.google.com/mail/");
    assert.equal(g.searchParams.get("view"), "cm");
    assert.equal(g.searchParams.get("fs"), "1");
    assert.equal(o.origin + o.pathname, "https://outlook.live.com/mail/0/deeplink/compose");
    for (const [u, subj] of [[g, "su"], [o, "subject"]]) {
      assert.equal(u.searchParams.get("to"), ME);
      assert.equal(u.searchParams.get(subj), m.subject, String(d));
      assert.equal(u.searchParams.get("body"), m.body, String(d));
      assert.equal(u.searchParams.get("body").split("\r\n").length, 4, "the body keeps its line breaks");
    }
    // line breaks are sent as %0D%0A, and nothing in the subject or body is left unencoded
    for (const u of [S.enquiryGmail(ME, d), S.enquiryOutlook(ME, d)]) {
      assert.ok(u.includes("%0D%0A"), u);
      assert.ok(!/[\s#]/.test(u), "no raw spaces, line breaks or # in " + u);
    }
  }
  // a domain too long for the mailto is dropped from all three, so they still agree
  const huge = "ü".repeat(400) + ".example";
  assert.equal(S.enquiryGmail(ME, huge), S.enquiryGmail(ME));
  assert.equal(S.enquiryOutlook(ME, huge), S.enquiryOutlook(ME));
});

// Just enough of the DOM for el() and wireCopy(): elements with children, text, attributes and listeners.
function withFakeDocument(fn) {
  class Node {
    constructor(tag) { this.tagName = tag.toUpperCase(); this.childNodes = []; this.attrs = {}; this.dataset = {}; this.className = ""; this.listeners = {}; }
    set textContent(v) { this.childNodes = [String(v)]; }
    get textContent() { return this.childNodes.map((c) => (typeof c === "string" ? c : c.textContent)).join(""); }
    append(...xs) { this.childNodes.push(...xs); }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
    addEventListener(t, f) { (this.listeners[t] ||= []).push(f); }
    *walk() { for (const c of this.childNodes) if (typeof c !== "string") { yield c; yield* c.walk(); } }
    // the text a sighted visitor sees: the offscreen "(opens in a new tab)" left out
    get seen() { return this.childNodes.map((c) => (typeof c === "string" ? c : c.className === "offscreen" ? "" : c.seen)).join(""); }
  }
  const before = globalThis.document;
  globalThis.document = { createElement: (t) => new Node(t) };
  try { return fn(); } finally { if (before === undefined) delete globalThis.document; else globalThis.document = before; }
}

test("the checker result's mailto link has the web-mail line under it, all three on the checked domain", () => {
  const cases = ENQUIRY_CASES.filter((d) => d != null);
  const fromPy = enquiryFromPython(cases);
  cases.forEach((d, i) => withFakeDocument(() => {
    const nodes = S.nextSteps(d, { help: true }, ME);
    assert.equal(nodes.length, 2, "the next-step line, then the web-mail line");
    const [nx, line] = nodes;
    const all = (n) => [...n.walk()];
    const mail = all(nx).filter((n) => n.tagName === "A");
    assert.equal(mail.length, 1);
    assert.equal(mail[0].dataset.enquiry, "", "marked so setEnquiryLinks keeps it on the checked domain");
    assert.equal(line.tagName, "P");
    assert.equal(line.className, "webmail");
    assert.equal(line.seen.trim(), "No mail app? Open in Gmail · Outlook · copy address");
    const web = (k) => all(line).filter((n) => n.dataset.enquiryWeb === k);
    const [g] = web("gmail"), [o] = web("outlook");
    // exactly what enquiry.py builds for this domain, which is what the price box links become
    assert.deepEqual([mail[0].href, g.href, o.href], fromPy[i], String(d));
    for (const a of [g, o]) {
      assert.equal(a.tagName, "A");
      assert.equal(a.target, "_blank");
      assert.equal(a.rel, "noopener noreferrer");
      assert.ok(all(a).some((n) => n.className === "offscreen" && n.textContent === " (opens in a new tab)"));
    }
    // all three carry the same recipient, subject and body
    const m = parseMailto(mail[0].href);
    for (const [u, subj] of [[new URL(g.href), "su"], [new URL(o.href), "subject"]]) {
      assert.equal(u.searchParams.get("to"), ME);
      assert.equal(u.searchParams.get(subj), m.subject, String(d));
      assert.equal(u.searchParams.get("body"), m.body, String(d));
    }
    // the copy button: the same markup as the price box's, wired to copy the address
    const [b] = all(line).filter((n) => n.tagName === "BUTTON");
    assert.equal(b.type, "button");
    assert.equal(b.className, "linkbtn");
    assert.equal(b.dataset.copy, ME);
    assert.equal(b.listeners.click?.length, 1);
    const [st] = all(line).filter((n) => n.className === "copied mono");
    assert.equal(st.getAttribute("role"), "status");
  }));
  // no web-mail line when the result doesn't offer to write
  withFakeDocument(() => {
    assert.equal(S.nextSteps("example.com", { help: false }, ME).length, 1);
    assert.equal(S.nextSteps("example.com", { help: false, unknown: true }, ME).length, 1);
  });
});

test("the checker result's web-mail line matches the one build.py bakes under the buttons", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const html = fs.readFileSync(path.join(__dirname, "..", "security", "index.html"), "utf8");
  const baked = html.match(/<p class="webmail">([\s\S]*?)<\/p>/)[1]
    .replace(/<span class="offscreen">[^<]*<\/span>/g, "").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
  withFakeDocument(() => {
    const [, line] = S.nextSteps("example.com", { help: true }, ME);
    assert.equal(line.seen.replace(/\s+/g, " ").trim(), baked);
  });
});

// ---------------------------------------------------------------- clock and menu
test("the clock says how far India is from the visitor", () => {
  assert.equal(S.relToIST(330), "same time as you");
  assert.equal(S.relToIST(0), "5h 30m ahead of you");
  assert.equal(S.relToIST(-300), "10h 30m ahead of you");
  assert.equal(S.relToIST(345), "15m behind you");
  assert.equal(S.relToIST(600), "4h 30m behind you");
  assert.equal(S.relToIST(270), "1h ahead of you");
});

test("the Ctrl K filter matches every word, in any order", () => {
  const t = "email security spf dkim dmarc pricing";
  assert.ok(S.matches(t, ""));
  assert.ok(S.matches(t, "  DMARC "));
  assert.ok(S.matches(t, "pricing email"));
  assert.ok(!S.matches(t, "email github"));
});

// ---------------------------------------------------------------- motion
test("scrambleChar keeps the kind of each character and leaves the rest alone", () => {
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  for (let i = 0; i < 500; i++) {
    assert.match(S.scrambleChar("P", rnd), /^[A-Z]$/);
    assert.match(S.scrambleChar("r", rnd), /^[a-z]$/);
    assert.match(S.scrambleChar("7", rnd), /^[0-9]$/);
  }
  assert.equal(S.scrambleChar("Z", () => 0.9999999), "Z", "the top of the range stays in the set");
  assert.equal(S.scrambleChar("Q", () => 1), "Z", "rnd() of exactly 1 can't run past the end");
  assert.equal(S.scrambleChar("a", () => 0), "a");
  for (const c of [" ", ".", "-", "é", "₹", ""]) assert.equal(S.scrambleChar(c, () => 0.5), c);
});

test("settleTimes settles the name left to right, ending at the total", () => {
  const t = S.settleTimes("Pranav H Nair");
  assert.equal(t.length, 13);
  assert.equal(t[6], null);
  assert.equal(t[8], null);
  const letters = t.filter((x) => x !== null);
  assert.equal(letters.length, 11);
  for (let i = 1; i < letters.length; i++) assert.ok(letters[i] > letters[i - 1], "strictly increasing");
  assert.equal(letters[letters.length - 1], 600);
  assert.equal(letters[0], Math.round(600 / 11));
  assert.deepEqual(S.settleTimes("ab", 100), [50, 100]);
});

test("revealRadius reaches the farthest corner of the viewport", () => {
  assert.equal(S.revealRadius(0, 0, 300, 400), 500);
  assert.equal(S.revealRadius(300, 400, 300, 400), 500);
  assert.equal(S.revealRadius(150, 200, 300, 400), 250);
  // a theme button near the top right of a phone screen
  assert.equal(S.revealRadius(350, 30, 390, 844), Math.hypot(350, 814));
  // a button scrolled above the viewport still covers it all
  assert.equal(S.revealRadius(1300, -40, 1366, 768), Math.hypot(1300, 808));
});

test("seqDelay spaces the checker rows 120 ms apart", () => {
  assert.deepEqual([0, 1, 2, 6].map((i) => S.seqDelay(i)), [0, 120, 240, 720]);
  assert.equal(S.seqDelay(3, 50), 150);
});

test("the head script keeps the theme logic and adds dc-wait only when motion is allowed", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
  const code = html.match(/<script>([^<]+)<\/script>/)[1];
  const crypto = require("node:crypto");
  const hash = "sha256-" + crypto.createHash("sha256").update(code).digest("base64");
  assert.ok(html.includes(`'${hash}'`), "the CSP allows the script by its hash");
  const run = (saved, reduce, hasMM = true) => {
    const classes = new Set(), dataset = {};
    const env = {
      localStorage: { getItem: () => saved },
      document: { documentElement: { dataset, classList: { add: (c) => classes.add(c) } } },
    };
    if (hasMM) env.matchMedia = (q) => ({ matches: q === "(prefers-reduced-motion: reduce)" && reduce });
    new Function(...Object.keys(env), code)(...Object.values(env));
    return { theme: dataset.theme, wait: classes.has("dc-wait") };
  };
  assert.deepEqual(run("dark", false), { theme: "dark", wait: true });
  assert.deepEqual(run("light", true), { theme: "light", wait: false });
  assert.deepEqual(run("purple", false), { theme: undefined, wait: true });
  assert.deepEqual(run(null, false, false), { theme: undefined, wait: false });
});

test("polylineLength measures a chart line from its points, so a hidden layout still draws in fully", () => {
  assert.equal(S.polylineLength([]), 0);
  assert.equal(S.polylineLength([{ x: 0, y: 0 }]), 0);
  assert.equal(S.polylineLength([{ x: 0, y: 0 }, { x: 3, y: 4 }, { x: 3, y: 10 }]), 11);
});

test("calSrc sets or removes only the theme parameter of the booking frame", () => {
  const base = "https://cal.com/pranavhnair/call?layout=month_view";
  assert.equal(S.calSrc(base, "dark"), base + "&theme=dark");
  assert.equal(S.calSrc(base + "&theme=dark", "light"), base + "&theme=light");
  assert.equal(S.calSrc(base + "&theme=dark", null), base);
  assert.equal(S.calSrc(base, null), base);
});
