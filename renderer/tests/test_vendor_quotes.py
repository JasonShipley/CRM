#!/usr/bin/env python3
"""New vendor quotes price the next quote by themselves, and stay budgetary.

What it holds:

  * with nothing on file every price is exactly today's (the tables in _vendor.py)
  * a filed FT-12 airlock quote reprices the airlock through _vendor.airlock(),
    /api/calc/airlock and a built quote — and the line says budgetary
  * a filed fan cost reprices the baghouse's fan; a cyclone quote its cyclone
  * a jump of more than 30%, or no readable price, waits on /admin/pricing and
    changes nothing until someone applies it; a rejected quote never prices
  * the same item from the same Drive file is filed once
  * screws, baghouses and ductwork are logged for a refit, not applied
  * dealers can't reach the API or the page, and see the new list price with no
    vendor, quote number or cost
  * every vendor-priced line, in every calculator and the intake quotes, is
    budgetary with the one wording, exactly once

    cd renderer && python3 tests/test_vendor_quotes.py
"""
import logging
import os
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ["RENDERER_DATA_DIR"] = tempfile.mkdtemp()
os.environ["SESSION_COOKIE_SECURE"] = "0"
os.environ.pop("SMTP_HOST", None)
logging.disable(logging.WARNING)

import accounts  # noqa: E402
import app as appmod  # noqa: E402
import calculators  # noqa: E402
import codes  # noqa: E402
import dealer_view  # noqa: E402
import quote_from_job  # noqa: E402
import vendor_quotes  # noqa: E402
from calculators import _vendor  # noqa: E402
from interpret import JobRequest  # noqa: E402

FAILS = []
JOB = dict(customer_company="Acme Feed", mill_model="XM-4430", motor_hp=200,
           product_match="Corn / Milo", product_confidence="stated", capacity_tph=15,
           screen_64ths=6, include_plenum=True, include_screw=True,
           include_air_system=True, dust_collection="cyclone")


def check(name, cond, detail=""):
    if not cond:
        FAILS.append(f"{name}{': ' + str(detail)[:300] if detail else ''}")


def sign_in(email):
    c = appmod.app.test_client()
    code, _ = codes.issue(email, "login")
    c.post("/login", data={"email": email, "step": "code", "code": code})
    return c


def line(lines, prefix):
    return next((l for l in lines if l["name"].startswith(prefix)), None)


def all_rows(result):
    return (result.get("lines") or []) + (result.get("options") or []) + \
        (result.get("netItems") or [])


def main():
    staff = sign_in("jason@usemce.com")
    accounts.save_dealer("dee@dealerco.com", "Dee", "DealerCo")
    dealer = sign_in("dee@dealerco.com")

    # 1. nothing on file: today's prices -------------------------------------
    ft12_before = _vendor.airlock("FT-12")[1]
    check("FT-12 is today's Airlanco basis", round(ft12_before, 2) == round(9026 / 0.70, 2),
          ft12_before)
    check("HE-39 is today's sold price", _vendor.cyclone_price("HE-39")[0] == 11950.0)
    fan_before = _vendor.fan_for("9-4")[5]
    check("the 9-4 fan cost is today's", fan_before == 3288, fan_before)

    # 2. a new FT-12 quote applies, and the line stays budgetary -----------------
    r = staff.post("/api/pricing/vendor-quotes", json={
        "family": "airlock", "model": "FT-12", "vendor": "Airlanco", "cost": 9800,
        "quoteNo": "024999", "date": "2026-12-01", "driveFileId": "drv-ft12",
        "driveLink": "https://drive.google.com/file/d/drv-ft12/view"}).get_json()
    rec = r["filed"][0]
    check("a quote within 30% applies at once", rec["status"] == "applied", rec)
    ft12_after = _vendor.airlock("FT-12")[1]
    check("the FT-12 now prices from it", round(ft12_after, 2) == round(9800 / 0.70, 2),
          ft12_after)
    # the airlock calculator sizes by displacement, so it picks among the valves
    # with one on file; refile the one it picks at its defaults
    calc = staff.post("/api/calc/airlock", json={}).get_json()
    al = line(calc["lines"], "Rotary Airlock")
    picked, was = al["sku"], al["unitPrice"]
    staff.post("/api/pricing/vendor-quotes", json={
        "family": "airlock", "model": picked, "vendor": "NEMO Feed",
        "sell": round(was * 1.05, 2), "date": "2026-12-01", "driveFileId": "drv-calc"})
    calc = staff.post("/api/calc/airlock", json={}).get_json()
    al = line(calc["lines"], "Rotary Airlock")
    check("the airlock calculator prices its pick from the filed quote",
          al and al["sku"] == picked and al["unitPrice"] == round(was * 1.05, 2),
          (picked, was, al and al["unitPrice"]))
    check("and the line is budgetary", al and al.get("budgetPrice")
          and _vendor.BUDGETARY in al["description"], al)
    q = quote_from_job.build(JobRequest(**JOB))
    qal = line(q["lines"], "Rotary Airlock")
    check("a built quote uses it", qal and qal["unitPrice"] == round(9800 / 0.70, 2),
          qal and qal["unitPrice"])

    dup = staff.post("/api/pricing/vendor-quotes", json={
        "family": "airlock", "model": "FT-12", "vendor": "Airlanco", "cost": 9800,
        "driveFileId": "drv-ft12"})
    check("the same item from the same file is filed once", dup.status_code == 400
          and "already" in dup.get_json()["refused"][0]["error"], dup.get_json())

    # 3. a big jump waits, a rejected quote never prices ---------------------------
    r = staff.post("/api/pricing/vendor-quotes", json={
        "family": "airlock", "model": "FT-12", "vendor": "Airlanco", "cost": 9800 * 1.4,
        "date": "2026-12-05", "driveFileId": "drv-ft12-b"}).get_json()
    big = r["filed"][0]
    check("a 40% jump is held", big["status"] == "held" and "+40%" in big["why"], big)
    check("and changes nothing yet", round(_vendor.airlock("FT-12")[1], 2) == round(9800 / 0.70, 2))
    page = staff.get("/admin/pricing").get_data(as_text=True)
    check("it waits on the Pricing page", "1 waiting for you" in page and big["id"] in page)
    staff.post("/admin/pricing", data={"id": big["id"], "action": "applied"})
    check("applying it prices from it",
          round(_vendor.airlock("FT-12")[1], 2) == round(9800 * 1.4 / 0.70, 2))
    staff.post("/admin/pricing", data={"id": big["id"], "action": "rejected"})
    check("rejecting it puts the earlier quote back",
          round(_vendor.airlock("FT-12")[1], 2) == round(9800 / 0.70, 2))
    noprice = staff.post("/api/pricing/vendor-quotes", json={
        "family": "cyclone", "model": "HE-39", "vendor": "NEMO Feed",
        "driveFileId": "drv-he39"}).get_json()["filed"][0]
    check("no readable price is held", noprice["status"] == "held", noprice)
    bad = staff.post("/admin/pricing", data={"id": noprice["id"], "action": "applied"})
    check("and cannot be applied", bad.status_code == 400)

    # 4. cyclones and fans --------------------------------------------------------
    staff.post("/api/pricing/vendor-quotes", json={
        "family": "cyclone", "model": "HE-39", "vendor": "NEMO Feed", "sell": 12500,
        "date": "2026-12-02", "driveFileId": "drv-he39-b"})
    check("a cyclone quote reprices it", _vendor.cyclone_price("HE-39")[0] == 12500)
    staff.post("/api/pricing/vendor-quotes", json={
        "family": "fan", "model": "BIMS 150", "vendor": "AirPro", "cost": 3500,
        "quoteNo": "Q120001", "date": "2026-12-03", "driveFileId": "drv-fan"})
    check("a fan cost reprices the baghouse's fan", _vendor.fan_for("9-4")[5] == 3500,
          _vendor.fan_for("9-4"))

    # 5. fitted families are logged ------------------------------------------------
    scr = staff.post("/api/pricing/vendor-quotes", json={
        "family": "screw", "model": '12" x 14 ft', "vendor": "SCC", "cost": 9100,
        "driveFileId": "drv-scr"}).get_json()["filed"][0]
    check("a screw quote is logged for the refit", scr["status"] == "logged", scr)
    check("listed on the Pricing page", "kept for the next model update"
          in staff.get("/admin/pricing").get_data(as_text=True))
    check("a non-https link is refused", staff.post("/api/pricing/vendor-quotes", json={
        "family": "airlock", "model": "PAV-10", "vendor": "Prater", "cost": 7000,
        "driveLink": "javascript:alert(1)"}).status_code == 400)
    g = staff.get("/api/pricing/vendor-quotes").get_json()
    check("the updater can see which Drive files are read",
          {"drv-ft12", "drv-fan"} <= set(g["driveFileIds"]), g["driveFileIds"])

    # 6. dealers ----------------------------------------------------------------
    check("a dealer can't read the quotes on file",
          dealer.get("/api/pricing/vendor-quotes").status_code == 403)
    check("or file one", dealer.post("/api/pricing/vendor-quotes", json={}).status_code == 403)
    check("or open the Pricing page", dealer.get("/admin/pricing").status_code == 403)
    check("no Pricing link for a dealer", "Pricing</a>" not in dealer.get("/").get_data(as_text=True))
    d = dealer.post("/api/calc/airlock", json={}).get_json()
    dal = line(d["lines"], "Rotary Airlock")
    check("a dealer sees the new list price", dal and dal["unitPrice"] == round(was * 1.05, 2),
          dal and dal["unitPrice"])
    check("still budgetary for the dealer", dal and dal.get("budgetPrice"))
    check("with no vendor, quote number or cost", not dealer_view.is_internal(str(d))
          and "024999" not in str(d))

    # 7. every vendor-priced line is budgetary, once, in one wording ----------------
    results = [calculators.run_with_defaults(k, {}) for k in calculators.CALCULATORS]
    results += [quote_from_job.build(JobRequest(**j)) for j in (
        JOB, {**JOB, "dust_collection": "baghouse", "combustible_dust": True},
        {**JOB, "air_swept": True, "air_pickup": "venturi",
         "dust_collection": "filter_receiver", "duct_run_ft": 60, "duct_elbows": 4})]
    vendor_names = ("Rotary Airlock", "Cyclone", "Fan", "Ductwork", "Screw Conveyor")
    seen = 0
    for res in results:
        for row in all_rows(res):
            desc = str(row.get("description") or "")
            name = str(row.get("name") or "")
            priced = (row.get("unitPrice") or 0) > 0
            if priced and any(n in name for n in vendor_names):
                seen += 1
                check(f"{name} is budgetary", row.get("budgetPrice"), name)
            if row.get("budgetPrice"):
                check(f"{name} says it once, in the one wording",
                      desc.count("Budgetary price") == 1 and _vendor.BUDGETARY in desc,
                      desc[-160:])
    check("vendor-priced lines were actually checked", seen >= 6, seen)

    if FAILS:
        print(f"vendor quotes: {len(FAILS)} problems")
        for f in FAILS:
            print("  " + f)
        return 1
    print("OK — a new vendor quote prices the next quote by itself, big jumps wait for "
          "a person, and every vendor line is budgetary.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
