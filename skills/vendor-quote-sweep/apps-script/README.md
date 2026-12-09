# Vendor quote sweep, the Google version (no Claude needed)

This saves vendor quotes from **your** Gmail into MCE's **Vendor Quotes** folder
every hour, by itself. Set it up once; it takes about five minutes.

You need edit access to the folder (MCE Quote Library → Vendor Quotes). If you
can't add a file there, ask Jason first.

## Set it up
1. Go to **script.google.com** and sign in with your @usemce.com account.
2. Click **New project**. Name it **MCE vendor quote sweep** (top left).
3. Delete everything in the editor. Paste in the whole of **Code.gs** (Jason
   sends it, or copy it from the repo), then click **Save** (the disk icon).
4. Click the **gear (Project Settings)** and tick **Show "appsscript.json"
   manifest file in editor**. Back in the editor, open **appsscript.json**,
   replace its contents with this folder's `appsscript.json`, and save.
5. At the top, choose **setup** in the function menu and click **Run**.
6. Google asks for permission. Click **Review permissions**, pick your account,
   then **Advanced → Go to MCE vendor quote sweep → Allow**.
   - It asks to read your Gmail (to find vendor quotes), to save files to Drive
     (to put them in the folder), and to run on a timer.
   - It never sends, forwards or deletes mail. The only change it makes to your
     mailbox is the label **Vendor Quote Saved** on the threads it has saved.
7. The first run looks back 90 days. After that it runs every hour. You're done.

## Check it's working
- Open the Vendor Quotes folder. New files look like
  `2026-12-01 Prater KT120126000000 - quote.pdf`.
- In Gmail, saved threads carry the **Vendor Quote Saved** label.
- In the script, **Executions** (on the left) shows each hourly run.

## What it catches, and what it doesn't
It saves PDF, Word and Excel attachments from the vendors listed in `VENDORS` at
the top of Code.gs, when the email or file looks like a quote: it says quote,
quotation, proposal, estimate, price, pricing or RFQ, or it carries a quote
number. It skips invoices, statements, payment notices, packing slips and
approval drawings.

It misses:
- a quote **forwarded** to you by a colleague;
- a quote sent from a vendor **not on the list**;
- a price written only in the email body.

Drop those into the folder yourself, or use the Claude version ("sweep my vendor
quotes"). To add a vendor, add a line to `VENDORS`, for example
`'newvendor.com': 'New Vendor',`, and save.

## Stop it
Choose **stop** in the function menu and click **Run**. Or delete the project
at script.google.com.
