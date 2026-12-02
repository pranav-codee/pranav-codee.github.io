---
title: What a DMARC report actually tells you
slug: what-a-dmarc-report-actually-tells-you
date: 2026-12-02
description: What arrives in your inbox after you publish a DMARC record, how to read each part of an aggregate report, and what the reports cannot tell you.
draft: false
---

Within a day or two of publishing a DMARC record with a `rua` address, email starts arriving at that address with attachments you can't easily open. Each one is a DMARC aggregate report. They look technical, but they answer one simple question: who is sending email that claims to be from your domain, and does it pass?

This post explains where the reports come from, what each part means, and what they leave out. It follows the current standards, both published in May 2026: [RFC 9989](https://www.rfc-editor.org/rfc/rfc9989), which defines DMARC, and [RFC 9990](https://www.rfc-editor.org/rfc/rfc9990), which defines aggregate reports. Together with [RFC 9991](https://www.rfc-editor.org/rfc/rfc9991) on failure reports, they replace RFC 7489, the original DMARC document. Where it helps, the post also quotes Google's and Microsoft's own help pages.

## Where the reports come from

Your DMARC record lives in DNS at `_dmarc.yourdomain`. The `rua` tag in it lists the addresses that should receive aggregate reports. Without it, mail providers must not send you any ([RFC 9989, section 4.7](https://www.rfc-editor.org/rfc/rfc9989#section-4.7)). When a provider receives a message whose From line uses your domain, it checks the message against your record, and later emails you a summary.

The standard asks providers to send aggregate reports at least once every 24 hours ([RFC 9989, section 5.3.8](https://www.rfc-editor.org/rfc/rfc9989#section-5.3.8)), and a report typically covers a single day, starting at midnight UTC ([RFC 9990, section 3.1.1.4](https://www.rfc-editor.org/rfc/rfc9990#section-3.1.1.4)). Google says reports are [usually sent once a day](https://knowledge.workspace.google.com/admin/security/about-dmarc-reports), and Microsoft says they are [typically sent once per day](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-dmarc-configure). Older guides mention an `ri` tag for asking for a different interval, and a `pct` tag for applying your policy to only part of your mail. RFC 9989 removed both ([appendix C.5](https://www.rfc-editor.org/rfc/rfc9989#appendix-C.5)).

The report itself is an XML file that should be compressed with GZIP, so the attachment usually ends in `.xml.gz` ([RFC 9990, section 3.5.2](https://www.rfc-editor.org/rfc/rfc9990#section-3.5.2)). The file name tells you who sent it, which domain it covers, and the start and end of the period, written as Unix timestamps.

## The three parts of a report

Every aggregate report has the same structure, defined in [section 3.1.1 of RFC 9990](https://www.rfc-editor.org/rfc/rfc9990#section-3.1.1). Here is a shortened example for a fictional domain, using IP addresses reserved for documentation:

```xml
<feedback xmlns="urn:ietf:params:xml:ns:dmarc-2.0">
  <version>1.0</version>
  <report_metadata>
    <org_name>mail.receiver.example</org_name>
    <email>dmarc-reports@mail.receiver.example</email>
    <report_id>12345</report_id>
    <date_range><begin>1790812800</begin><end>1790899199</end></date_range>
  </report_metadata>
  <policy_published>
    <domain>shop.example</domain>
    <p>none</p>
    <adkim>r</adkim><aspf>r</aspf>
  </policy_published>
  <record>
    <row>
      <source_ip>192.0.2.17</source_ip>
      <count>42</count>
      <policy_evaluated>
        <disposition>none</disposition>
        <dkim>pass</dkim><spf>fail</spf>
      </policy_evaluated>
    </row>
    <identifiers><header_from>shop.example</header_from></identifiers>
    <auth_results>
      <dkim><domain>shop.example</domain><selector>google</selector><result>pass</result></dkim>
      <spf><domain>bounces.newsletter.example</domain><result>pass</result></spf>
    </auth_results>
  </record>
</feedback>
```

<!-- diagram: report-parts -->

**`report_metadata`** says who sent the report and which period it covers. The `begin` and `end` values are counted in seconds since 1 January 1970.

**`policy_published`** is your DMARC record as the provider saw it. If it doesn't match what you think you published, check your DNS.

**`record`** is where the useful information is. Each one covers a group of messages: the IP address they came from, how many there were, and their results. A busy report has many.

## Reading a record

Start with `source_ip` and `count`. This row says the provider received 42 messages from 192.0.2.17. Your first job is to put a name to each address: your email provider, your invoicing tool, your newsletter service, or something you don't recognise.

Then compare the two sets of results, because they answer different questions.

`auth_results` holds the raw checks. It shows which domain DKIM checked, with the selector it used, and which domain SPF checked, each with its result. In the example both passed, but SPF passed for `bounces.newsletter.example`, not for `shop.example`.

`policy_evaluated` is DMARC's verdict. Here `dkim` and `spf` can only be `pass` or `fail`, and RFC 9990 defines them as the result of the alignment test ([section 3.1.1.9](https://www.rfc-editor.org/rfc/rfc9990#section-3.1.1.9)). Alignment means the check passed for a domain that matches the one in the From line ([RFC 9989, section 4.4](https://www.rfc-editor.org/rfc/rfc9989#section-4.4)). By default alignment is relaxed, so `mail.shop.example` counts as matching `shop.example`. That is why SPF shows `pass` in one place and `fail` in the other: it passed, but for someone else's domain.

A message passes DMARC if at least one of the two passes with alignment ([RFC 9989, section 5.3.5](https://www.rfc-editor.org/rfc/rfc9989#section-5.3.5)). So the 42 messages above pass, thanks to DKIM.

Finally, `disposition` is what the provider did with these messages: `none`, `quarantine` or `reject`, or `pass` for mail that passed DMARC under a policy of `quarantine` or `reject` ([RFC 9990, appendix A](https://www.rfc-editor.org/rfc/rfc9990#appendix-A)). While your policy is `p=none`, it will normally say `none`, even for mail that failed.

## Patterns worth knowing

- **Your service, failing both checks.** The service is sending as your domain without a DKIM record set up for it, or with one that was removed. Fix it before you tighten your policy, or its mail will be treated as suspicious along with the forgeries.
- **An address you don't recognise, failing both.** It may be a service someone in the business signed up for and forgot to mention, or it may be someone forging your domain. Ask around before you assume it's forgery. Once your policy is `quarantine` or `reject`, failing messages like these are the ones it acts on.
- **DKIM passing, SPF not aligned.** The messages still pass DMARC. This is what happens when a service uses its own domain for SPF, as in the example above.

## What the reports don't tell you

They contain counts and results, not messages. RFC 9990 says aggregate reports include no individual email addresses and no message content ([section 7.2](https://www.rfc-editor.org/rfc/rfc9990#section-7.2)).

They are not a complete count of your mail either, because not every provider sends them. Microsoft, for example, [says Microsoft 365 sends aggregate reports](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-dmarc-configure#dmarc-for-inbound-mail-into-microsoft-365) for mail it receives only as long as the receiving domain's MX record points directly to Microsoft 365.

Failure reports, requested with the `ruf` tag and defined in RFC 9991, are a separate kind of report about individual messages. Not every provider sends them. [Gmail doesn't support the `ruf` tag](https://knowledge.workspace.google.com/admin/security/set-up-dmarc), and Microsoft says Microsoft 365 doesn't send them even when a valid `ruf` address is published.

## Making them manageable

Both Google and Microsoft recommend a dedicated mailbox or group for reports, rather than someone's own inbox. Google also suggests considering a third-party service to read them.

If the `rua` address belongs to a different organisation's domain, such as a reporting service, that domain has to publish a TXT record saying it accepts your reports, at a name like `yourdomain._report._dmarc.theirdomain`, with the value `v=DMARC1`. Without it, providers must ignore the address ([RFC 9990, section 4](https://www.rfc-editor.org/rfc/rfc9990#section-4)).

The reports are what make a stricter policy safe. RFC 9989 notes that domain owners usually start with `p=none` ([section 5.1.4](https://www.rfc-editor.org/rfc/rfc9989#section-5.1.4)). [Google](https://knowledge.workspace.google.com/admin/security/set-up-dmarc) and [Microsoft](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-dmarc-configure) recommend the same gradual approach. Once every source you recognise passes, you can tighten the policy with much less risk of blocking your own mail.

If you would like help reading yours, I [set up and monitor DMARC for small businesses](../security.html). The [sample report](../security/sample/index.html) shows what three weeks of these files look like once they are summed up.
