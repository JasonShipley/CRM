# Vendor quotes: from inboxes to prices

```
people's Gmail ──sweep──▶ Drive: MCE Quote Library / Vendor Quotes ──updater──▶ quotes.usemce.com
 (Claude skill or          (one folder, every vendor quote PDF)      (weekday     (airlocks, cyclones and
  Apps Script, or by hand)                                            mornings)    fans reprice; every vendor
                                                                                   line says budgetary)
```

## The folder
- **MCE Quote Library / Vendor Quotes**, ID `1f1EIKV_1crhplBBK326tjPY1-bFTDVjS`,
  https://drive.google.com/drive/folders/1f1EIKV_1crhplBBK326tjPY1-bFTDVjS
- **File names:** `YYYY-MM-DD Vendor QuoteNo - what.pdf`. Files saved before the
  sweep keep the vendor's own names (`…_KT100126082900.pdf`, `SCC H51980CK.docx`).
  The sweeps and the updater read the quote number from either form.
- **Who can save into it (writers):** Jason (owner), JB, Paula, Magda, Mike,
  Lorand, accounting and Vid.
- **Who else can open it**, both inherited from MCE Quote Library:
  - anyone at usemce.com who has the link (view only);
  - the `mce-quote-drive` service account (read).

  To limit it to the named people, open the folder's **Share** settings and set
  **General access** to Restricted. Do this in Drive, and decide it there: it
  changes access for people who use the link today.

## Getting quotes in
Pick any of these; they don't save the same quote twice.
1. **Claude skill**, `skills/vendor-quote-sweep/`. Build it with
   `python3 skills/vendor-quote-sweep/build_skill.py` and upload
   `dist/vendor-quote-sweep.zip` to the claude.ai organization's skills. Each
   person, with the Gmail and Drive connectors on, says **"set up my vendor
   quote sweep"**. It sweeps 90 days back, then schedules itself for weekday
   mornings. It reads each email, so it catches forwarded quotes and prices
   written in the body.
2. **Apps Script**, `skills/vendor-quote-sweep/apps-script/`. Each person
   follows its README (about five minutes). It runs hourly inside Google with no
   Claude. It's rule-based: PDF, Word and Excel attachments from the vendor
   domains in `VENDORS`.
3. **By hand:** drag the PDF into the folder.

Vendors, the domains they send from, and their quote-number patterns are in
`skills/vendor-quote-sweep/reference/vendors.md`. When MCE starts buying from a
new vendor, add it there and to `VENDORS` in `Code.gs`.

## Into the prices: the updater
The app keeps what it read in `vendor_quotes.json` in the data volume
(`renderer/vendor_quotes.py`):
- **Airlocks, cyclones and fans** price from the newest applied quote straight
  away. No deploy is needed.
- **A jump of more than 30%, or no readable price**, waits on **Pricing**
  (`/admin/pricing`) for one click.
- **Screws, baghouses and ductwork** are logged for the next refit of their
  models.
- **Every line priced from a vendor basis** says *"Budgetary price — vendor
  pricing subject to change"*, however recent the quote.

The **updater** is a weekday-morning Claude Code scheduled task on this repo,
with the Google Drive connector. It reaches the app with a staff API token,
saved as a network secret for quotes.usemce.com and never written into the
repo. Its standing prompt:

> Read new vendor quotes into the MCE price book. Steps:
> 1. `GET https://quotes.usemce.com/api/pricing/vendor-quotes` and note
>    `driveFileIds`.
> 2. List the Drive folder `1f1EIKV_1crhplBBK326tjPY1-bFTDVjS`. For each file
>    whose ID isn't in `driveFileIds`, read it and find each priced item.
> 3. File each item with `POST /api/pricing/vendor-quotes` (`{"items": [...]}`).
>    Each item carries:
>    - `family`: airlock, cyclone, fan, screw, baghouse, duct, nfpa or other;
>    - `model`, as the app knows it: an airlock number from `AIRLOCK_QUOTES` or
>      `AIRLOCK_DISPLACEMENT`, a cyclone series such as HE-39 or H74, or an
>      AirPro fan model such as BIMS 150;
>    - `vendor` (the manufacturer);
>    - `cost` (what MCE pays) or `sell` (a price MCE quoted a customer);
>    - `quoteNo`, `date` (YYYY-MM-DD) and `expires`;
>    - `description` and `capacity`;
>    - `driveFileId` and `driveLink`.
> 4. Copy prices exactly as printed, never rounded. A quote that offers several
>    builds (cast iron and stainless) is one item per build, each with its build
>    in `description`. Anything you can't match to a model is `family: other`.
>    A file that isn't a quote (a capacity table, a brochure) is filed as
>    `family: other` with no price, so it isn't read again.
> 5. Report what was applied, held and logged. Don't change code, commit, or
>    contact anyone.

**Create the task only once the server runs this branch.** Until then the folder
fills up and nothing is lost; the first run catches up.
