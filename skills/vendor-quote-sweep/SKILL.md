---
name: vendor-quote-sweep
description: Sweeps the person's Gmail for quotes MCE received from its equipment vendors (Prater, AirPro, NEMO Feed, LETEK, SCC, Kice, Nolin, Boss Products and others) and saves each quote PDF into MCE's shared Google Drive "Vendor Quotes" folder, named and de-duplicated, so the quote builder's price book updates itself. Use when someone says "sweep my vendor quotes", "save my vendor quotes", "set up my vendor quote sweep", or when a scheduled vendor-quote sweep runs. Never replies, forwards, deletes or sends anything.
---

# Vendor quote sweep

MCE keeps every quote its vendors send in one Google Drive folder:

- **Folder:** MCE Quote Library / **Vendor Quotes**
- **Folder ID:** `1f1EIKV_1crhplBBK326tjPY1-bFTDVjS`
- **Link:** https://drive.google.com/drive/folders/1f1EIKV_1crhplBBK326tjPY1-bFTDVjS

The quote builder reads that folder every weekday morning and reprices airlocks,
cyclones and fans from the newest quotes. So a vendor quote that sits only in
someone's inbox never makes it into MCE's prices. This skill moves them over.

It needs the person's **Gmail** and **Google Drive** connectors. If either is
missing, say which one and stop: "Turn on the Gmail (or Google Drive) connector
in Claude's settings, then ask me again."

If the folder is not found or saving is refused, the person doesn't have edit
access. Say: "Ask Jason to add you to the Vendor Quotes folder," and stop.

## Two ways to be asked

### "Set up my vendor quote sweep"
1. Check both connectors, and that the folder opens.
2. Run **the sweep** below over the **last 90 days**.
3. Make it run itself. If you can create scheduled tasks here, create one with
   these settings:
   - **Name:** "Vendor quote sweep"
   - **When:** weekdays at 7:40 in the morning, in the person's time zone (ask
     for it if you don't know it)
   - **Prompt:** "Run the vendor-quote-sweep skill over the last 3 days. It
     already runs on a schedule, so don't offer or create another."
   - Pass the Gmail and Google Drive connectors.

   If you can't create scheduled tasks, tell the person how to add that task
   themselves, with the same name, time and prompt.
4. Report what was saved, then "This will now run every weekday morning."

### "Sweep my vendor quotes" (or the scheduled run)
Run **the sweep** over the period asked for. The default is the last 3 days.

## The sweep

1. **Find candidates.** Search Gmail with this query, replacing `{N}` with the
   number of days:
   ```
   newer_than:{N}d has:attachment -label:"Vendor Quote Saved" -in:drafts
   ({from:VENDOR_DOMAINS} OR subject:(quote OR quotation OR proposal OR estimate OR "price"))
   ```
   Fill in `VENDOR_DOMAINS` from `reference/vendors.md`, as
   `from:prairiestatesind.com OR from:praterindustries.com …`. Also look at
   quotes **forwarded by a colleague** at usemce.com. The vendor is whoever sent
   the forwarded message.

2. **Keep only inbound vendor quotes.** Read each thread. Keep a message when:
   - a **supplier** sent MCE a **price for something MCE would buy**: a quote,
     a quotation, a proposal to MCE, or a "budgetary" or "estimate" with prices;
   - the price is in an attachment (PDF, or a Word or Excel quote), or written in
     the email body.

   **Skip:**
   - invoices, statements, POs and order acknowledgements;
   - shipping and tracking notices, and catalogs or price sheets with no quote
     number (unless they carry prices for specific models);
   - anything **MCE sent**: MCE's own proposals to customers;
   - quotes customers or dealers sent MCE for their own business;
   - insurance, software and anything that isn't equipment or parts.

   When unsure, skip it and list it at the end under **"Not sure"**.

3. **Name it** `YYYY-MM-DD Vendor QuoteNo - what.pdf`. For example:
   - `2026-10-01 Prater KT100126082900 - PAV-14 airlock.pdf`
   - `2026-04-28 NEMO Feed 20260428 - HE cyclones.pdf`

   The parts:
   - **Date:** the quote's own date if it shows one, otherwise the email's date.
   - **Vendor:** the manufacturer, not the rep. Prairie States sends Prater's
     quotes, so the file says Prater. The names are in `reference/vendors.md`.
   - **QuoteNo:** the vendor's quote number, using the patterns in
     `reference/vendors.md`. If there is none, use `noQuote`.
   - **what:** 2–5 words naming the equipment.
   - Keep the original extension: `.pdf`, `.docx` or `.xlsx`.

4. **Don't save twice.** Search the folder for the quote number
   (`parentId = '1f1EIKV_1crhplBBK326tjPY1-bFTDVjS' and title contains
   'KT100126082900'`). If it is already there, don't save it again. A **rev 2**
   or **rev 3** of a quote is a new file: put `rev2` or `rev3` after the number.

5. **Save it.** Download the attachment with Gmail's attachment tool, then create
   the file in the folder with Google Drive's create-file tool:
   - set the parent to the folder ID;
   - keep the file's own type, and don't convert it to a Google Doc.

   A **price written only in the email body** is saved as a short PDF instead:
   the vendor, sender, date and subject, then the body word for word.
   **Never retype or round a price.**

6. **Label the thread** `Vendor Quote Saved`, creating the label if it doesn't
   exist, so the next sweep skips it.

7. **Report**, briefly:
   - **saved**, one line each: file name and vendor;
   - **already there**, as a count;
   - **not sure**, with the subject and sender, so the person can drop the file
     into the folder by hand if it is a quote.

## Hard rules
- **Only read and save.** Never reply, forward, send, delete, archive or mark as
  read. Adding the `Vendor Quote Saved` label is the only change to the mailbox.
- **Save only into the Vendor Quotes folder.** Never share it, never change its
  sharing, and never copy a quote anywhere else. These are MCE's costs, and some
  vendors' pricing (Boss Products) is confidential.
- **Never save quotes MCE sends to customers or dealers.** That folder is for
  what MCE pays.
- **Don't edit what you save.** The file goes in exactly as the vendor sent it.
  Only the name changes.
