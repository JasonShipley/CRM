/**
 * MCE vendor quote sweep — Google Apps Script.
 *
 * Runs hourly inside the person's own Google account. It finds vendor quote
 * attachments in their Gmail and saves them into MCE's shared Drive folder
 * "MCE Quote Library / Vendor Quotes", named
 * "YYYY-MM-DD Vendor QuoteNo - original name". The quote builder reads that
 * folder every weekday and updates its prices.
 *
 * Rule-based: a message counts when it comes from a vendor domain listed below
 * and carries a PDF, Word or Excel attachment. A rep or a colleague forwarding a
 * vendor's quote from a domain not listed is missed. Drop those into the folder
 * by hand, or use the Claude version of this sweep.
 *
 * It only reads mail and adds one label ("Vendor Quote Saved"). It never sends,
 * forwards, deletes or archives anything.
 *
 * Install: see README.md. Run setup() once, and allow it.
 */

// MCE Quote Library / Vendor Quotes
var FOLDER_ID = '1f1EIKV_1crhplBBK326tjPY1-bFTDVjS';
var LABEL = 'Vendor Quote Saved';
var LOOKBACK_DAYS = 3;          // each hourly run looks this far back; the label stops repeats

// sender domain -> the name that goes in the file (the manufacturer, even when a
// rep sends it). Keep in step with ../reference/vendors.md.
var VENDORS = {
  'praterindustries.com': 'Prater',
  'prairiestatesind.com': 'Prater',
  'airprofan.com': 'AirPro',
  'dynamicairsolutions.us': 'AirPro',
  'nemofeed.com': 'NEMO Feed',
  'letekdcg.com': 'LETEK',
  'airlanco.com': 'Airlanco',
  'bossproductsamerica.com': 'Boss Products',
  'screwconveyor.com': 'SCC',
  'kice.com': 'Kice',
  'nolinmilling.com': 'Nolin',
  'lambtonconveyor.com': 'Lambton',
  'go4b.com': '4B',
  'universalindustries.com': 'Universal Industries',
  'americanfabricfilter.com': 'American Fabric Filter',
  'jlcomponents.com': 'JL Components',
  'rapat.com': 'Rapat',
  'renold.com': 'Renold',
  'worldwideelectric.com': 'WorldWide Electric',
  'baghouse.com': 'Baghouse.com'
};

// Attachments and subjects that are paperwork, not quotes.
var SKIP_NAME = /invoice|statement|packing|bill of lading|\bbol\b|tracking|ack(nowledg)?ment|remit|w-?9|credit app/i;
var SKIP_SUBJECT = /invoice|statement|past due|remit|payment|order confirm|acknowledg|shipped|tracking|approval drawing/i;
// A message has to look like a quote: the subject or the file says so, or a
// quote number turns up. Keeps out line cards, drawings and catch-up emails.
var QUOTE_SIGNAL = /quot(e|ation)|proposal|estimate|pric(e|ing)|\brfq\b|budget/i;
var KEEP_TYPE = /\.(pdf|docx?|xlsx?)$/i;
var QUOTE_NO = [
  /KT\d{12}(?:\s*rev\s*\d+)?/i,                   // Prater (file names run it on: _KT1001…)
  /\bQ-?\d{5,7}(?:R\d+)?\b/i,                      // AirPro, Boss
  /\bH\d{5}[A-Z]{2}\d?\b/,                         // SCC
  /\bQ\d{2}-\d{3,5}\b/i,                           // Lambton
  // "Quote # 172401", "Quotation No. 24-118" — a quote number has a digit in it
  /\b(?:quote|quotation|est(?:imate)?)\s*(?:#|no\.?|id)?\s*[:\-]?\s*((?=[A-Z\-]*\d)[A-Z0-9][A-Z0-9\-]{3,})/i
];


/** Run once: installs the hourly sweep, and sweeps the last 90 days now. */
function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'sweep') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('sweep').timeBased().everyHours(1).create();
  sweepDays_(90);
}

/** Stops the hourly sweep. */
function stop() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'sweep') ScriptApp.deleteTrigger(t);
  });
}

/** What the hourly trigger runs. */
function sweep() {
  sweepDays_(LOOKBACK_DAYS);
}

function sweepDays_(days) {
  var folder = DriveApp.getFolderById(FOLDER_ID);
  var label = GmailApp.getUserLabelByName(LABEL) || GmailApp.createLabel(LABEL);
  var from = Object.keys(VENDORS).map(function (d) { return 'from:' + d; }).join(' OR ');
  var query = 'newer_than:' + days + 'd has:attachment -label:"' + LABEL + '" (' + from + ')';
  var existing = existingNames_(folder);
  var saved = 0;

  GmailApp.search(query, 0, 100).forEach(function (thread) {
    thread.getMessages().forEach(function (msg) {
      var vendor = vendorFor_(msg.getFrom());
      if (!vendor) return;                                     // a colleague's reply in the thread
      if (SKIP_SUBJECT.test(msg.getSubject())) return;         // invoices, statements, drawings
      msg.getAttachments({includeInlineImages: false}).forEach(function (att) {
        var name = att.getName() || '';
        if (!KEEP_TYPE.test(name) || SKIP_NAME.test(name)) return;
        var quoteNo = quoteNumber_(name + ' ' + msg.getSubject() + ' ' + msg.getPlainBody().slice(0, 4000));
        if (!quoteNo && !QUOTE_SIGNAL.test(msg.getSubject() + ' ' + name)) return;
        var fileName = Utilities.formatDate(msg.getDate(), Session.getScriptTimeZone(), 'yyyy-MM-dd') +
            ' ' + vendor + ' ' + (quoteNo || 'noQuote') + ' - ' + name;
        if (isSaved_(existing, fileName, vendor, quoteNo)) return;     // already in the folder
        folder.createFile(att.copyBlob().setName(fileName));
        remember_(existing, fileName, vendor, quoteNo);
        saved++;
      });
    });
    thread.addLabel(label);
  });
  console.log('Vendor quote sweep: saved ' + saved + ' file(s).');
}

function vendorFor_(fromHeader) {
  var m = String(fromHeader).toLowerCase().match(/@([a-z0-9.\-]+)/);
  if (!m) return null;
  var domain = m[1];
  for (var d in VENDORS) {
    if (domain === d || domain.slice(-(d.length + 1)) === '.' + d) return VENDORS[d];
  }
  return null;
}

function quoteNumber_(text) {
  for (var i = 0; i < QUOTE_NO.length; i++) {
    var m = String(text).match(QUOTE_NO[i]);
    if (m) return (m[1] || m[0]).replace(/\s+/g, '').replace(/rev/i, 'rev');
  }
  return '';
}

/** Everything already in the folder, so a quote saved by anyone (this script,
 *  the Claude sweep, or by hand under the vendor's own file name) is not saved
 *  again. Keyed by file name, by "vendor quoteNo", and by the quote number alone. */
function existingNames_(folder) {
  var seen = {};
  var files = folder.getFiles();
  while (files.hasNext()) {
    var n = files.next().getName();
    var m = n.match(/^\d{4}-\d{2}-\d{2} (.+?) ([^ ]+) - /);   // "date Vendor QuoteNo - what"
    remember_(seen, n, m ? m[1] : '', m && m[2] !== 'noQuote' ? m[2] : quoteNumber_(n));
  }
  return seen;
}

function remember_(seen, fileName, vendor, quoteNo) {
  seen['f:' + fileName.toLowerCase()] = true;
  if (quoteNo) {
    seen['q:' + quoteNo.toLowerCase()] = true;
    if (vendor) seen['v:' + (vendor + ' ' + quoteNo).toLowerCase()] = true;
  }
}

function isSaved_(seen, fileName, vendor, quoteNo) {
  return !!(seen['f:' + fileName.toLowerCase()] ||
            (quoteNo && (seen['q:' + quoteNo.toLowerCase()] ||
                         seen['v:' + (vendor + ' ' + quoteNo).toLowerCase()])));
}
