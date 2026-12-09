#!/usr/bin/env python3
"""Vendor quotes on file: the price book that keeps itself current.

Every vendor quote lands in the Drive folder "MCE Price Book / Vendor Quotes",
from people's email sweeps (skills/vendor-quote-sweep) or by hand. The daily
price-book updater reads each new PDF and posts what it priced here
(POST /api/pricing/vendor-quotes). From then on the calculators price that item
from the newest quote, through calculators/_vendor.py, with no code change and no
deploy. Lines priced from a vendor basis are always budgetary.

What happens to a posted quote:

    applied   an airlock, cyclone or fan with a readable price within 30% of
              today's — it prices the next quote straight away
    held      no readable price, or more than 30% from today's price — a mis-read
              PDF must not reprice every dealer's proposal, so a person glances at
              it on /admin/pricing and applies or rejects it
    logged    a family priced by a fitted model rather than a model-number table
              (screws, baghouse $/ft², ductwork): kept for the next refit
    rejected  turned down on /admin/pricing

The file is append-only in spirit: records change status, never disappear, so the
history of every price stays with its source PDF.
"""
import datetime
import json
import os
import pathlib
import re
import secrets
import threading

from calculators import _vendor

DATA_DIR = pathlib.Path(os.environ.get("RENDERER_DATA_DIR")
                        or (pathlib.Path(__file__).resolve().parent / "data"))
FILE = DATA_DIR / "vendor_quotes.json"

APPLIED_FAMILIES = ("airlock", "cyclone", "fan")
LOGGED_FAMILIES = ("screw", "baghouse", "duct", "nfpa", "other")
FAMILIES = APPLIED_FAMILIES + LOGGED_FAMILIES
HOLD_ABOVE = 0.30                       # a jump bigger than this waits for a person
STATUSES = ("applied", "held", "logged", "rejected")

_lock = threading.Lock()
_cache = {"mtime": None, "rows": []}


def _read():
    try:
        mtime = FILE.stat().st_mtime
    except FileNotFoundError:
        return []
    if _cache["mtime"] != mtime:
        try:
            _cache["rows"] = json.loads(FILE.read_text())
        except (OSError, ValueError):
            return list(_cache["rows"])
        _cache["mtime"] = mtime
    return list(_cache["rows"])


def _write(rows):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1, sort_keys=True))
    tmp.replace(FILE)
    _cache["mtime"] = None


def norm(model):
    """'PAV-14', 'pav 14' and 'PAV14' are one model."""
    return re.sub(r"[\s\-_]", "", str(model or "")).upper()


def _num(v):
    try:
        n = float(str(v).replace("$", "").replace(",", ""))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


# ------------------------------------------------------------ the lookup --

def latest(family, model):
    """The newest applied quote for this item, for calculators/_vendor.py."""
    want = norm(model)
    best = None
    for r in _read():
        if r.get("status") == "applied" and r.get("family") == family \
                and norm(r.get("model")) == want:
            key = (r.get("date") or "", r.get("addedAt") or "")
            if best is None or key > (best.get("date") or "", best.get("addedAt") or ""):
                best = r
    return best


_vendor.set_quote_source(latest)


def current_price(family, model):
    """What the item prices at today, as the number a new quote is compared to:
    MCE's sell price for airlocks and cyclones, the vendor cost for fans (the fan
    markup is applied later)."""
    if family == "airlock":
        found = _vendor.airlock(model)
        return found[1] if found and found[1] else None
    if family == "cyclone":
        price, _basis = _vendor.cyclone_price(model)
        return price
    if family == "fan":
        newer = latest("fan", model)
        if newer and newer.get("cost"):
            return float(newer["cost"])
        for row in _vendor.AIRPRO_FANS.values():
            if norm(row[0]) == norm(model):
                return float(row[5])
    return None


def offered_price(family, rec):
    """The same number from the quote being filed."""
    if family == "fan":
        return _num(rec.get("cost"))
    return _vendor.record_price(rec)


# -------------------------------------------------------------- filing --

class Refused(ValueError):
    """A quote that cannot be filed, with the reason to give back."""


def add(data, by=""):
    """File one priced item from one vendor quote. Returns the stored record."""
    family = str(data.get("family") or "").strip().lower()
    model = str(data.get("model") or "").strip()
    vendor = str(data.get("vendor") or "").strip()
    if family not in FAMILIES:
        raise Refused(f"family must be one of {', '.join(FAMILIES)}")
    if not model:
        raise Refused("model is required — the model number as the app knows it, "
                      "e.g. FT-12, PAV-14, HE-39, BIMS 150")
    if not vendor:
        raise Refused("vendor is required")
    cost, sell = _num(data.get("cost")), _num(data.get("sell"))
    date = str(data.get("date") or "").strip()
    if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise Refused("date must be YYYY-MM-DD")
    drive_id = str(data.get("driveFileId") or "").strip()
    link = str(data.get("driveLink") or "").strip()
    if link and not link.startswith("https://"):
        raise Refused("driveLink must be an https:// link to the PDF in Drive")

    rec = {
        "id": "vq" + secrets.token_hex(5),
        "family": family, "model": model, "vendor": vendor,
        "cost": cost, "sell": sell,
        "quoteNo": str(data.get("quoteNo") or "").strip(),
        "date": date or datetime.date.today().isoformat(),
        "expires": str(data.get("expires") or "").strip(),
        "description": str(data.get("description") or "").strip()[:600],
        "capacity": str(data.get("capacity") or "").strip()[:200],
        "driveFileId": drive_id,
        "driveLink": link,
        "note": str(data.get("note") or "").strip()[:600],
        "addedBy": by, "addedAt": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    with _lock:
        rows = _read()
        if drive_id and any(r.get("driveFileId") == drive_id and norm(r.get("model")) == norm(model)
                            for r in rows):
            raise Refused("this item from this file is already on file")
        before = current_price(family, model) if family in APPLIED_FAMILIES else None
        offered = offered_price(family, rec)
        rec["previous"] = round(before, 2) if before else None
        rec["offered"] = round(offered, 2) if offered else None
        if family not in APPLIED_FAMILIES:
            rec["status"], rec["why"] = "logged", ("priced by a fitted model — kept for "
                                                   "the next refit")
        elif not offered:
            rec["status"], rec["why"] = "held", "no readable price"
        elif before and abs(offered / before - 1) > HOLD_ABOVE:
            rec["status"] = "held"
            rec["why"] = (f"{(offered / before - 1) * 100:+.0f}% against today's "
                          f"{before:,.2f} — more than {HOLD_ABOVE:.0%}, so a person checks it")
        else:
            rec["status"], rec["why"] = "applied", ""
        rows.append(rec)
        _write(rows)
    return rec


def set_status(rec_id, status, by=""):
    """Apply or reject a held quote (or reject an applied one)."""
    if status not in ("applied", "rejected"):
        raise Refused("status must be applied or rejected")
    with _lock:
        rows = _read()
        for r in rows:
            if r.get("id") == rec_id:
                if status == "applied" and r.get("family") not in APPLIED_FAMILIES:
                    raise Refused("that family is priced by a fitted model, not applied "
                                  "quote by quote")
                if status == "applied" and not offered_price(r["family"], r):
                    raise Refused("that quote has no readable price to apply")
                r["status"] = status
                r["decidedBy"], r["decidedAt"] = by, datetime.datetime.now().isoformat(
                    timespec="seconds")
                _write(rows)
                return r
    raise Refused("no such quote on file")


def listing(limit=200):
    """Newest first."""
    rows = _read()
    rows.sort(key=lambda r: (r.get("addedAt") or ""), reverse=True)
    return rows[:limit]


def drive_ids():
    """Every Drive file already read, so the updater skips it."""
    return sorted({r["driveFileId"] for r in _read() if r.get("driveFileId")})
