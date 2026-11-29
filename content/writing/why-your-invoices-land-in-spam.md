---
title: Why your invoices land in spam
slug: why-your-invoices-land-in-spam
date: 2026-11-29
description: A plain guide for small business owners to SPF, DKIM and DMARC, the four mistakes that most often send invoices to spam, and how to fix them safely.
---

You send an invoice. The customer says it never arrived. A week later they find it in their spam folder, next to lottery wins and fake courier notices. If this has happened more than once, the wording of your email is rarely the cause. Far more often, it is three settings on your domain that nobody set up, or that were set up once and later broken.

This post explains what those settings are, the mistakes I see most often in small businesses, and how to fix them without disturbing your email.

## How a mail provider decides whom to trust

When Gmail or Outlook receives a message that claims to be from your business, it cannot tell on sight whether that is true. Anyone can type any address into the From line, just as anyone can write any return address on an envelope. So the receiving provider looks up your domain's public records and asks three questions.

### SPF: is the sender on the guest list?

SPF is a list, published by you, of the servers allowed to send email for your domain. Think of the guest list at the gate of a wedding hall. If the server delivering the message is on the list, SPF passes. If it is not, SPF fails.

### DKIM: is the seal intact?

DKIM adds a digital signature to every message you send. The matching public key sits in your domain's records, and the receiving provider uses it to check the signature. It works like the sealed envelope your bank sends a new cheque book in: if the seal is unbroken and carries the bank's mark, you know who sent it and that nobody opened it on the way.

### DMARC: what should the guard do?

DMARC ties the two together. It tells providers what you would like done with a message that claims to be from you but fails both checks: deliver it anyway, send it to spam, or refuse it. It also asks providers to send you a daily report of who has been sending email in your name, which is how you discover senders you had forgotten about.

DMARC has one more rule that matters. The domain that passed SPF or DKIM has to match the domain in the From line. A tool that passes SPF for its own domain, while putting your address in the From line, does not count.

## What the large providers now expect

[Google's email sender guidelines](https://support.google.com/a/answer/81126) require all senders to personal Gmail accounts to use SPF or DKIM. Bulk senders, meaning those sending more than 5,000 messages a day to Gmail accounts, must use SPF, DKIM and DMARC. These requirements started on 1 February 2024.

[Microsoft announced](https://techcommunity.microsoft.com/blog/microsoft-defender-for-office-365-blog/strengthening-email-ecosystem-outlook%E2%80%99s-new-requirements-for%C2%A0high%E2%80%90volume-senders/4399730) that from 5 May 2025, Outlook.com, Hotmail and Live addresses route mail from domains sending over 5,000 messages a day that fail SPF, DKIM and DMARC to the Junk folder, and may later reject it. For DMARC, Microsoft asks for a policy of at least p=none, aligned with SPF or DKIM.

Most small businesses send far fewer than 5,000 messages a day, so the bulk rules do not apply to them. The rule for all senders does: if you send to Gmail addresses, you are expected to have SPF or DKIM in place. And below the bulk threshold, authentication still affects how your mail is filtered. A message that passes all three checks gives the spam filter one less reason to doubt it.

## Four common causes

### 1. A tool sends as you without being authorised

Your invoicing software, your online store and your newsletter service may all send email with your address in the From line. Each one has to be authorised in your domain's records, usually with a DKIM record that the tool gives you in its settings. If nobody added it, every invoice that tool sends fails the checks, even though email from your own mailbox works perfectly. It is one of the most common causes, and an easy one to miss: the tool appears to work on the first day, and the problem only shows up later, in your customers' spam folders.

### 2. Two SPF records on one domain

A domain may have only one SPF record. It is easy to end up with two: an old web host added one years ago, and later someone added another for Google Workspace or Microsoft 365. With two records, neither one counts. SPF fails for every message you send, from every service. The fix is to merge them into a single record.

### 3. DKIM never switched on

Google Workspace and Microsoft 365 both support DKIM signing with your own domain, but someone has to switch it on in the admin console and add a record to your DNS. Many businesses set up their mailboxes, see email flowing, and never take this step. Their mail then rests on SPF alone, and if SPF is also broken, nothing passes.

### 4. No DMARC record

Without DMARC, providers have no instruction from you about forged mail, and you receive no reports. You cannot see that your invoicing tool is failing, or that someone else is sending email in your name. Adding a DMARC record in monitoring mode is safe, because it blocks nothing.

## What to do about it

### Check

Start by reading your domain's public records. The [free checker on my site](../security.html#check) does this in your browser in a few seconds and tells you, in plain language, whether SPF, DKIM and DMARC are in place. It cannot see everything, but it will catch duplicate SPF records, a missing DMARC record and, for Google Workspace and Microsoft 365, DKIM that was never switched on.

Then make a list of every service that sends email as your business. Ask whoever handles accounts, sales and marketing. Invoices, payment reminders, order confirmations from your online store, the newsletter and appointment reminders all count.

### Fix

Merge any duplicate SPF records into one that covers your email provider and any tool that asks to be added. Switch on DKIM in your email provider's admin console, and add the DKIM records that each tool shows in its settings. Then publish a DMARC record with p=none, which asks for reports and changes nothing about delivery.

Before changing anything, write down each record's old value. Every change is a line of text in your DNS, so any step can be undone in minutes if it causes trouble.

### Monitor, then enforce

Leave DMARC at p=none for two to four weeks and read the reports. They show every service sending in your name and whether it passes. When every real sender passes, move to p=quarantine, which asks mail providers to send failing mail to spam, and later to p=reject, which asks them to refuse it. Moving straight to enforcement without watching first is how a business ends up sending its own invoices to spam.

## Where this leaves you

None of this needs new software or a large budget. It is a few lines in your DNS, set up carefully and watched for a few weeks. Once it is done, your invoices have a much better chance of reaching the inbox, and it becomes far harder for someone else to send email that looks like it came from you.

If you would rather have someone do it with you, I [set up SPF, DKIM and DMARC for small businesses](../security.html) for a flat fee. You can see [a sample of the report you would receive](../security/sample/index.html) before deciding.
