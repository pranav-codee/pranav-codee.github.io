---
title: Why your invoices land in spam
slug: why-your-invoices-land-in-spam
date: 2026-11-29
description: A plain guide for small business owners to SPF, DKIM and DMARC, the four mistakes that most often send invoices to spam, and how to fix them safely.
---

You send an invoice, and a week later the customer finds it in their spam folder. The wording is rarely the cause. Usually it is three settings on your domain that nobody set up, or that later broke.

## How a mail provider decides whom to trust

Anyone can put any address in the From line, just as anyone can write any return address on an envelope. So Gmail or Outlook checks your domain's public records with three questions.

<!-- diagram: checkpoints -->

### SPF: is the sender on the guest list?

SPF is your published list of the servers allowed to send email for your domain, like the guest list at the gate of a wedding hall. A server on the list passes; any other fails.

### DKIM: is the seal intact?

DKIM adds a digital signature to every message, checked against a public key in your domain's records. It works like the sealed envelope your bank sends a new cheque book in: an unbroken seal with the bank's mark shows who sent it and that nobody opened it on the way.

### DMARC: what should the guard do?

DMARC tells providers what you would like done with a message that claims to be from you but fails both checks: deliver it anyway, send it to spam, or refuse it. It also asks for daily reports of who sends email in your name, which reveal senders you had forgotten.

The domain that passed must also match the From line, so a tool that passes SPF for its own domain while using your address does not count.

## What the large providers now expect

Since 1 February 2024, [Google's email sender guidelines](https://support.google.com/a/answer/81126) have required all senders to personal Gmail accounts to use SPF or DKIM, and bulk senders, those sending more than 5,000 messages a day to Gmail accounts, to use SPF, DKIM and DMARC.

[Microsoft announced](https://techcommunity.microsoft.com/blog/microsoft-defender-for-office-365-blog/strengthening-email-ecosystem-outlook%E2%80%99s-new-requirements-for%C2%A0high%E2%80%90volume-senders/4399730) that from 5 May 2025, Outlook.com, Hotmail and Live addresses route mail that fails SPF, DKIM and DMARC from domains sending over 5,000 messages a day to the Junk folder, and may later reject it. It asks for a DMARC policy of at least p=none, aligned with SPF or DKIM.

Most small businesses send far fewer, so only the rule for all senders applies. Still, a message that passes all three checks gives the spam filter one less reason to doubt it.

## Four common causes

### 1. A tool sends as you without being authorised

Your invoicing software, online store and newsletter service may all send with your address in the From line. Each has to be authorised in your domain's records, usually with a DKIM record from the tool's settings, or everything it sends fails while your own mailbox works perfectly. A common cause, and easy to miss.

### 2. Two SPF records on one domain

A domain may have only one SPF record, yet many have two: one added years ago by an old web host, and another added later for Google Workspace or Microsoft 365. With two, neither counts, and SPF fails for every message from every service. The fix is to merge them into one.

<!-- diagram: spf-two-records -->

### 3. DKIM never switched on

Google Workspace and Microsoft 365 support DKIM with your own domain, but someone has to switch it on in the admin console and add a DNS record. Many never do, so their mail rests on SPF alone, and if SPF is broken too, nothing passes.

### 4. No DMARC record

Without DMARC, providers have no instruction from you about forged mail, and you get no reports, so failing tools and forgers go unseen. In monitoring mode it blocks nothing, so it is safe.

## What to do about it

### Check

The [free checker on my site](../security.html#check) reads your domain's public records in your browser. It cannot see everything, but it catches duplicate SPF records, a missing DMARC record and, for Google Workspace and Microsoft 365, DKIM that was never switched on.

Then ask whoever handles accounts, sales and marketing for every service that sends as your business: invoices, reminders, store orders, newsletters.

### Fix

Merge duplicate SPF records into one that covers your email provider and any tool that asks to be added. Switch on DKIM in your provider's admin console, and add the DKIM records each tool shows. Then publish DMARC with p=none, which asks for reports and changes nothing about delivery. Write down each record's old value first: every change is a line of text in your DNS, so any step can be undone in minutes.

### Monitor, then enforce

Leave DMARC at p=none for two to four weeks and read the reports. When every real sender passes, move to p=quarantine, which asks mail providers to send failing mail to spam, and later to p=reject, which asks them to refuse it. Enforcing without watching first can send your own invoices to spam.

<!-- diagram: monitor-enforce -->

None of this needs new software or a large budget, just a few lines in your DNS, set up carefully and watched for a few weeks. If you would rather have someone do it with you, I [set up SPF, DKIM and DMARC for small businesses](../security.html) for a flat fee. You can see [a sample of the report you would receive](../security/sample/index.html) before deciding.
