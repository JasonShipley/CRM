#!/usr/bin/env python3
"""The quote form on an iPhone: line items fit, can be read, and can be typed into.

Drives the real app in Chromium as an iPhone 15 (and once at desktop width), with
a dealer's draft of seven lines. What it holds:

  * nothing is wider than the phone — not the page, not a line
  * every description box is wide enough to read and edit (300 px or more)
  * Qty, Unit price, Disc % and Line total are all on screen, labelled
  * no field is under 16 px, so iOS does not zoom in when one is tapped
  * the number fields bring up the number pad
  * changing a quantity moves the subtotal, and a blank line total shows its price
  * the mic button does not cover the save bar's total
  * at desktop width the line items are still the table

Skips (exit 0, with a message) where there is no Chromium to drive.

    cd renderer && python3 tests/test_phone_layout.py
"""
import logging
import os
import pathlib
import sys
import tempfile
import threading

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ["RENDERER_DATA_DIR"] = tempfile.mkdtemp()
os.environ["SESSION_COOKIE_SECURE"] = "0"
os.environ.pop("SMTP_HOST", None)
logging.disable(logging.WARNING)

try:
    from playwright.sync_api import sync_playwright
except ImportError:                                    # pragma: no cover
    print("SKIP — Playwright is not installed here.")
    sys.exit(0)
from werkzeug.serving import make_server  # noqa: E402

import accounts  # noqa: E402
import app as appmod  # noqa: E402
import codes  # noqa: E402

FAILS = []
JOB = dict(customer_company="Acme Feed", mill_model="XM-4430", motor_hp=200,
           product_match="Pet Food (high fat)", product_confidence="stated",
           capacity_tph=15, screen_64ths=6,
           feeder=dict(diameter_in="10", cup_type="ss", rows=8, magnet_clean="scmaa"),
           include_plenum=True, include_screw=True, include_air_system=True)
CHROMIUM = [os.environ.get("CHROMIUM_PATH"), "/opt/pw-browsers/chromium"]


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}{': ' + str(detail)[:300] if detail else ''}")


def launch(p):
    for exe in [e for e in CHROMIUM if e and os.path.exists(e)] + [None]:
        try:
            return p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        except Exception:                              # noqa: BLE001
            continue
    return None


def sign_in(page, base, email):
    page.goto(base + "/login")
    page.fill("input[name=email]", email)
    page.click("button[type=submit]")
    code, _ = codes.issue(email, "login")
    page.fill("input[name=code]", code)
    page.click("button[type=submit]")
    page.wait_for_load_state()


MEASURE = """() => {
  const vw = document.documentElement.clientWidth;
  const rows = [...document.querySelectorAll('#lines-body tr')];
  const r = (el) => el.getBoundingClientRect();
  const off = (el) => r(el).left < -0.5 || r(el).right > vw + 0.5;
  const fields = ['quantity', 'unitPrice', 'discountPercent', 'amount'];
  return {
    vw, page: document.documentElement.scrollWidth, rows: rows.length,
    wideRows: rows.filter(off).length,
    descWidths: rows.map((tr) => Math.round(r(tr.querySelector('textarea')).width)),
    offFields: rows.flatMap((tr, i) => fields.filter((f) => off(tr.querySelector(`[data-f="${f}"]`)))
                                         .map((f) => `line ${i + 1} ${f}`)),
    labels: rows.length ? [...rows[0].querySelectorAll('td[data-label]')].map(
      (td) => getComputedStyle(td, '::before').content) : [],
    small: [...document.querySelectorAll('input, select, textarea')]
      .filter((e) => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 16)
      .map((e) => (e.dataset.f || e.name || e.id || e.type) + ' ' + getComputedStyle(e).fontSize)
      .slice(0, 8),
    noPad: rows.length ? fields.filter((f) => !rows[0].querySelector(`[data-f="${f}"]`)
      .getAttribute('inputmode')) : [],
    headShown: getComputedStyle(document.querySelector('#lines thead')).display !== 'none',
    micOnBar: (() => { const m = document.querySelector('#mce-voice-btn'),
      b = document.querySelector('.savebar');
      return !!(m && b && r(m).bottom > r(b).top && r(m).top < r(b).bottom); })(),
  };
}"""


def main():
    accounts.save_dealer("dee@dealerco.com", "Dee", "DealerCo")
    server = make_server("127.0.0.1", 0, appmod.app, threaded=True)
    base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = launch(p)
            if not browser:
                print("SKIP — no Chromium to drive here.")
                return 0
            ctx = browser.new_context(**p.devices["iPhone 15"])
            page = ctx.new_page()
            sign_in(page, base, "dee@dealerco.com")
            draft = page.request.post(base + "/api/voice/draft", data={"job": JOB}).json()
            saved = page.request.post(base + "/api/quotes",
                                      data={**draft["quote"], "name": "Phone job"}).json()
            page.goto(base + saved["editUrl"])
            page.wait_for_selector("#lines-body tr")
            m = page.evaluate(MEASURE)

            check("a draft with several lines to look at", m["rows"] >= 5, m["rows"])
            check("the page is no wider than the phone", m["page"] <= m["vw"], m)
            check("no line runs off the side", m["wideRows"] == 0, m["wideRows"])
            check("every description is wide enough to read",
                  min(m["descWidths"]) >= 300, m["descWidths"])
            check("every number field is on screen", not m["offFields"], m["offFields"])
            check("the numbers are labelled",
                  [l.strip('"') for l in m["labels"]]
                  == ["SKU", "Qty", "Unit price", "Disc %", "Line total"], m["labels"])
            check("no field small enough for iOS to zoom into", not m["small"], m["small"])
            check("the number fields bring up the number pad", not m["noPad"], m["noPad"])
            check("the table header is folded away", not m["headShown"])
            check("the mic sits clear of the save bar and its total", not m["micOnBar"])

            before = page.text_content("#t-subtotal")
            first = page.locator("#lines-body tr").first
            unit = float(first.locator('[data-f="unitPrice"]').input_value() or 0)
            first.locator('[data-f="quantity"]').fill("2")
            after = page.text_content("#t-subtotal")
            check("a new quantity moves the subtotal", unit == 0 or after != before,
                  (before, after))
            ph = first.locator('[data-f="amount"]').get_attribute("placeholder")
            check("a blank line total shows its price", unit == 0 or ph.startswith("$"), ph)

            remove = first.locator(".rm")
            box = remove.bounding_box()
            check("Remove is big enough to tap", box and box["height"] >= 44, box)
            ctx.close()

            desk = browser.new_context(viewport={"width": 1280, "height": 900})
            page = desk.new_page()
            sign_in(page, base, "dee@dealerco.com")
            page.goto(base + saved["editUrl"])
            page.wait_for_selector("#lines-body tr")
            d = page.evaluate(MEASURE)
            check("at desktop width it is still the table", d["headShown"])
            check("and its labels are not shown",
                  all(l in ("none", "normal") for l in d["labels"]), d["labels"])
            desk.close()
            browser.close()
    finally:
        server.shutdown()

    if FAILS:
        print(f"phone layout: {len(FAILS)} problems")
        for f in FAILS:
            print("  " + f)
        return 1
    print("OK — line items fit an iPhone, read and type comfortably, and stay a table "
          "on a desktop.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
