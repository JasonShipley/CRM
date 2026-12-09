#!/usr/bin/env python3
"""Build a full draft proposal from a structured JobRequest.

Nothing in here asks a language model anything. It takes the fields a rep stated
(see interpret.py), runs MCE's calculators, and assembles the proposal in the
shape MCE's own Equipment Proposals use — design basis, scope and pricing,
options, furnished-by-others, schedule, commercial terms.

Anything the rep left open, the calculators could not size, or MCE has no
calculator for yet comes through as an open item and prints orange on the
proposal, matching MCE's "orange items require MCE input before release"
convention on a draft.
"""
import datetime
import re

import calculators
import render_ctx
from calculators import _pricing, _vendor, airsystem, nfpa
from calculators.baghouse import MILL_CFM_PER_IN2
from calculators._data import PRODUCTS
from calculators._fmt import money

FALLBACK_PLENUM_VELOCITY = "300"

# An air-swept mill on a drop-down air pan pulls more air than a plain plenum: the
# pan is sized on 1.25 x the mill screen area before the 1.3 CFM-per-in² basis the
# calculator already applies, so the requirement is 1.25 x 1.3 = 1.625 x screen
# area. Jason, 2026-09-25. The hammermill calculator has no air-swept option, so
# the factor is applied here and the design basis shows the whole chain.
AIR_SWEPT_FACTOR = 1.25
FALLBACK_TROUGH = "45"

STANDARD_BY_OTHERS = [
    "Motor starters, VFDs and motor control",
    "Controls, PLC programming and instrumentation beyond the switches listed in Section 2",
    "Concrete, foundations, floor openings, anchor bolts and support steel",
    "Infeed to the feeder, and conveyance from the discharge",
    "Installation, millwright, electrical and start-up labor",
]

TERMS = ("Payment: 50% down with order, balance before shipment. Prices are in US dollars "
         "and exclude sales tax, freight and installation. Warranty per MCE standard terms "
         "and conditions.")


# Corporate suffixes MCE leaves out of a proposal reference: their own
# Mid-States Companies quote is MCEQ2609MIDSTATESR1, not ...MIDSTATESCOMPANIESR1.
_SUFFIXES = {"COMPANIES", "COMPANY", "INC", "INCORPORATED", "LLC", "LLP", "LTD",
             "CORP", "CORPORATION", "CO", "GROUP", "HOLDINGS", "INTERNATIONAL"}


def _slug(name, limit=16):
    """Customer part of a proposal reference: whole words only, never cut mid-word."""
    words = [w for w in re.split(r"[^A-Za-z0-9]+", (name or "").upper()) if w]
    words = [w for w in words if w not in _SUFFIXES] or words
    out = ""
    for w in words:
        if len(out) + len(w) > limit:
            break
        out += w
    return out or (words[0][:limit] if words else "CUSTOMER")


def quote_number(company, today=None):
    """MCE's proposal reference: MCEQ + YYMM + CUSTOMER + R1."""
    d = today or datetime.date.today()
    return f"MCEQ{d:%y%m}{_slug(company)}R1"


def _product(job):
    """Resolve the rep's product wording to a row in MCE's index table."""
    if job.product_match:
        for p in PRODUCTS:
            if p["name"] == job.product_match:
                return p
    return None


def _validity(today=None):
    d = today or datetime.date.today()
    year_end = datetime.date(d.year, 12, 31)
    if (year_end - d).days < 30:
        year_end = datetime.date(d.year + 1, 12, 31)
    return year_end


# MCE's grain/feed conveying velocity, the duct calculator's own default.
DUCT_VELOCITY_FPM = 4000


def _hp_number(label):
    """"200 HP" -> 200.0, so a motor named as text still finds its cost."""
    m = re.search(r"([\d.]+)", str(label or ""))
    return float(m.group(1)) if m else None


def _size_only(job, issued, open_items, delivery_weeks):
    """Air-system sizing with no mill quote behind it."""
    cfm = getattr(job, "system_cfm", None)
    form = {"cleaner": job.dust_collection or "baghouse",
            "airSwept": "1" if getattr(job, "air_swept", False) else "",
            "combustible": "1" if getattr(job, "combustible_dust", False) else "",
            "material": job.product_as_written or "",
            "indoors": "" if getattr(job, "indoor_install", None) is None
                       else ("1" if job.indoor_install else "0")}
    if cfm:
        form.update({"mode": "cfm", "cfm": cfm})
    elif job.mill_model:
        form.update({"mode": "millModel", "millModel": job.mill_model})
    else:
        open_items.append(
            "Sizing request with neither an airflow nor a mill model — give a CFM, or "
            "name the mill, and this sizes the whole air train.")
        form = None

    result = calculators.run("airsystem", form) if form else {"error": "no basis"}
    lines, design, sizing, options = [], [], [], []
    qty = max(1, int(job.quantity or 1))
    if getattr(job, "combustible_dust", False):
        design.append(nfpa.design_basis(job.product_as_written))
    if not result.get("error"):
        lines = [{**l, "quantity": qty} for l in result["lines"]]
        # The chain builds the protection options itself, off the vessel it sized.
        options = [{**o, "quantity": qty} for o in result.get("options", [])]
        open_items.extend(result.get("warnings", []))
        sizing.append({"calculator": result["calculator"], "inputs": form,
                       "formula": result.get("formula", ""),
                       "outputs": result.get("outputs", []),
                       "warnings": result.get("warnings", [])})
        design.append({"parameter": "System airflow", "value": f'{result["cfm"]:,} CFM',
                       "notes": result.get("formula", "")})
        design.append({"parameter": "Air cleaning",
                       "value": airsystem.CLEANER_LABELS.get(result["cleaner"],
                                                             result["cleaner"].title()),
                       "notes": "A filter — baghouse or hopper-bottom receiver — cleans the "
                                "air and the fan discharges to atmosphere after it. A "
                                "cyclone has no filter, so the fan ducts to atmosphere."})
    else:
        open_items.append(f'Air system could not be sized: {result["error"]}')

    what = job.product_as_written or "the mill air system"
    quote = {
        "name": f"Air System Sizing — {what}"
                + (f" ({qty} systems)" if qty > 1 else ""),
        "quoteNumber": quote_number(job.customer_company, issued),
        "status": "DRAFT",
        "customer": {"company": job.customer_company or "",
                     "contact": job.customer_contact or "",
                     "email": "", "phone": "", "street1": "", "street2": "",
                     "city": "", "state": "", "postcode": "", "country": ""},
        "preparedBy": "JASON_SHIPLEY",
        "project": f"Air system sizing — {what}",
        "comments": ("Midwest Custom Engineering is pleased to provide the following air "
                     "system sizing and budgetary pricing. This covers the air train "
                     "only — no mill is included."),
        "lines": lines,
        "netItems": [],
        "designBasis": design,
        "byOthers": ["Mill, feeder and plenum — not included in this sizing",
                     "Installation, supports and electrical"],
        "schedule": render_ctx.schedule_with_delivery(delivery_weeks),
        "options": options,
        "openItems": open_items,
        "sizing": sizing,
        "terms": TERMS,
        "expirationDate": "",
        "deliveryWeeks": delivery_weeks or "",
        "designBasisNote": f"as requested, {issued:%b %-d, %Y}",
        "basis": f"Basis: sizing request of {issued:%b %-d, %Y}, sized by MCE's own "
                 "calculators",
        "validity": render_ctx.VALIDITY,
        "fob": render_ctx.FOB,
    }
    _vendor.budgetary_pass(quote["lines"], quote["options"], quote["netItems"])
    return quote


def build(job, today=None, delivery_weeks=None):
    """JobRequest -> (quote dict, open items). Never raises on a thin request.

    `delivery_weeks` fills the delivery line on the schedule — "10-12", "14", or
    None. MCE's lead time moves with the backlog, so there is no default: left
    unset the line stays a blank for someone to fill, rather than carrying a
    number nobody stood behind.
    """
    open_items = list(job.ambiguities or [])
    issued = today or datetime.date.today()

    # A sizing-only request skips the mill entirely: the rep wants the air train for
    # an airflow or a mill they already have, not a mill quote. It still goes through
    # the same chain the quote builder uses, so the numbers are the same ones.
    if getattr(job, "sizing_only", False):
        return _size_only(job, issued, open_items, delivery_weeks)
    # MCE's own proposals attribute the design basis to a person and a date. A quote
    # built from a typed request is attributed to the request itself — naming an
    # engineer who did not review it would be worse than naming nothing.
    design_basis_note = f"as requested, {issued:%b %-d, %Y}"
    basis_line = (f"Basis: sales request of {issued:%b %-d, %Y}, sized by MCE's own "
                  "calculators")
    design = []
    lines = []
    by_others = list(STANDARD_BY_OTHERS)
    sizing = []
    # The vessel a deflagration vent would go on, once something sizes one.
    vessel = None

    qty = max(int(job.quantity or 1), 1)
    product = _product(job)
    company = job.customer_company or ""

    # --- what the rep gave us, and what is missing ---------------------------
    pph = job.capacity_pph or (job.capacity_tph * 2000 if job.capacity_tph else None)
    if not pph:
        open_items.append("Throughput was not stated — the mill cannot be sized without it.")
    if not job.screen_64ths:
        open_items.append("Screen size was not stated — the mill cannot be sized without it.")
    if not product:
        open_items.append(
            f"No MCE index-table product matches "
            f"\"{job.product_as_written or 'the product'}\" — engineering to confirm the "
            "grinding index, screen area per HP and bulk density before this is quoted.")
    elif job.product_confidence != "stated":
        open_items.append(
            f"Product read as \"{product['name']}\" ({job.product_confidence}) from "
            f"\"{job.product_as_written}\". The pet food entries grind very differently — "
            "confirm before release.")

    # Both of these are read by the air-system section below, which runs whether or
    # not the mill could be sized — a request that names an air system but no product
    # still has to produce a proposal rather than an exception.
    air_swept = bool(getattr(job, "air_swept", False))
    system_cfm = 0.0
    result = None
    if pph and job.screen_64ths and product:
        feeder = job.feeder
        rows = feeder.rows
        if rows is None and feeder.as_written:
            open_items.append(
                f"Feeder rows unclear in \"{feeder.as_written}\" — sized from the mill screen "
                "width instead. Confirm the row count.")
        form = {
            "pph": pph,
            "screen64": job.screen_64ths,
            "index": product["index"],
            "sqInHp": product["sqInHp"],
            "bulkDensity": product["bulkDensity"],
            "family": "grain",
            "millModel": job.mill_model or "",
            "plenumVelocity": FALLBACK_PLENUM_VELOCITY,
            "feederDia": feeder.diameter_in or "10",
            "cupType": feeder.cup_type or "nylon",
            # the book's multiplier, not the calculator form's blanket 2.00
            "feederMult": _vendor.feeder_multiplier(feeder.cup_type or "nylon"),
            "rowCount": rows if rows is not None else "",
            "magnetClean": feeder.magnet_clean or "sma",
            "trough": FALLBACK_TROUGH,
            "runLength": 0,
            # so the screw prices to the quote's own date, not the wall clock
            "today": issued.isoformat(),
        }
        result = calculators.run("hammermill", form)
        # Every air item downstream sizes off one number. Without an air-swept pan
        # that is the calculator's own plenum CFM; with one it is 1.25x higher.
        system_cfm = (result.get("plenum_cfm") or 0) * (AIR_SWEPT_FACTOR if air_swept else 1)
        if result.get("error"):
            open_items.append(f"Hammermill sizing failed: {result['error']}")
            result = None
        else:
            open_items.extend(result.get("warnings", []))
            sizing.append({"calculator": result["calculator"], "inputs": form,
                           "formula": result.get("formula", ""),
                           "outputs": result.get("outputs", []),
                           "warnings": result.get("warnings", [])})

    out = {o["label"]: o["value"] for o in (result or {}).get("outputs", [])}

    # --- the rep's stated motor vs what the math says ------------------------
    motor = out.get("Motor size")
    if job.motor_hp and motor:
        stated = f"{job.motor_hp:g} HP"
        if stated != motor:
            open_items.append(
                f"The request says a {stated} motor; {pph:,.0f} PPH at index "
                f"{product['index']} through a {job.screen_64ths:g}/64\" screen calculates "
                f"to {motor}. Confirm which governs before release.")
    elif job.motor_hp and not motor:
        open_items.append(f"Motor stated as {job.motor_hp:g} HP but the mill could not be "
                          "sized to check it.")

    # --- design basis ---------------------------------------------------------
    def row(parameter, value, notes="", needs_input=False):
        design.append({"parameter": parameter, "value": value, "notes": notes,
                       "needsInput": needs_input})

    row("Product", product["name"] if product else (job.product_as_written or "TBD"),
        f'As described: "{job.product_as_written}"' if job.product_as_written else "",
        needs_input=not product)
    if getattr(job, "combustible_dust", False):
        # Stated by the rep, never inferred from the material. It belongs next to the
        # product because it is a property of the product, and it prints as an item
        # needing MCE input: the protection package waits on the dust hazard analysis.
        dust_row = nfpa.design_basis(job.product_as_written)
        row(dust_row["parameter"], dust_row["value"], dust_row["notes"], needs_input=True)
    row("Number of mills", f"{qty} × {out.get('Mill', 'TBD')}",
        "Direct drive, dual grinding chamber" if result else "", needs_input=not result)
    if pph:
        row("Capacity", f"{pph / 2000:g} TPH ({pph:,.0f} PPH) per mill",
            f"At grinding index {product['index']}" if product else "", needs_input=not product)
    else:
        row("Capacity", "TBD", "Not stated in the request", needs_input=True)
    row("Screen size", f'{job.screen_64ths:g}/64"' if job.screen_64ths else "TBD",
        "One set of screens per mill included" if job.screen_64ths else "",
        needs_input=not job.screen_64ths)
    if result:
        row("Mill drive", f"{motor}, {out.get('Rotor', '')}",
            "460 V/3/60 TEFC premium efficiency — motor priced separately")
        # Fit commentary (headroom, undersize) is internal only — it belongs in
        # the open-items list the customer never sees, not on the proposal.
        row("Screen area", f"{out.get('Mill screen area', '')}",
            "Mild steel with AR liners; hammers hard faced and heat treated")
        if job.include_air_system or job.include_plenum:
            if air_swept and result:
                row("Air relief through mill", f"{system_cfm:,.0f} CFM",
                    f'{result["screen_area"]:,} in² screen × {AIR_SWEPT_FACTOR:g} '
                    f"(air-swept drop-down pan) × {MILL_CFM_PER_IN2} CFM/in²")
            else:
                row("Air relief through mill", f"{out.get('Plenum airflow', 'TBD')}",
                    f"At {FALLBACK_PLENUM_VELOCITY} FPM plenum design velocity")
        row("Feeder", out.get("Rotary feeder", "TBD"),
            f"{out.get('Feeder shaft speed', '')} at 90% cup fill"
            + (f'; {job.feeder.magnet_clean and "magnet adapter included"}'
               if job.feeder.magnet_clean else ""))
    row("Installation", "By others", "MCE start-up assistance available at standard rates")

    # --- scope of supply -------------------------------------------------------
    if result:
        # An air system normally implies a plenum for the mill to relieve into — unless
        # the pickup is a venturi, which replaces the plenum outright.
        venturi = getattr(job, "air_pickup", None) == "venturi"
        wanted = {"Hammermill": True,
                  "Rotary Feeder": True,
                  "Plenum Chamber": bool(job.include_plenum
                                         or (job.include_air_system and not venturi)),
                  "Screw Conveyor": job.include_screw}
        for line in result["lines"]:
            keep = next((v for k, v in wanted.items() if k in line["name"]), True)
            if not keep:
                continue
            lines.append({**line, "quantity": qty})

    # --- air system -------------------------------------------------------------
    if job.include_air_system:
        screen_area = result.get("screen_area") if result else None
        # A baghouse unless the rep named a cyclone: MCE's standard air relief is a
        # filter, and with one the fan ducts to atmosphere after it — no cyclone.
        want_cyclone = getattr(job, "dust_collection", None) == "cyclone"
        # A filter receiver is the same filter with a hopper under it — same cloth,
        # same fan, so it goes through the same sizing with the build flagged.
        want_receiver = getattr(job, "dust_collection", None) == "filter_receiver"
        # An air-swept mill has no plenum discharge: the ground product leaves through
        # the air pickup, so the filter has to collect it and drop it out. That means a
        # filter receiver, not a bin vent, whether or not the rep said so.
        if air_swept and not want_cyclone and not want_receiver:
            want_receiver = True
            if getattr(job, "dust_collection", None):
                open_items.append(
                    f'The request named a {job.dust_collection}, but the mill is '
                    "air-swept: the product is carried to the filter, so it needs a "
                    "hopper to discharge it. Quoted as a filter receiver — confirm.")
            else:
                open_items.append(
                    "Air-swept, so the filter is quoted as a hopper-bottom receiver "
                    "rather than a bin vent: the product comes over with the air and has "
                    "to drop out of the filter, which a plenum-mount bin vent cannot do.")
        bh_style = "receiver" if want_receiver else "plenum"
        if screen_area and not want_cyclone:
            bh = calculators.run("baghouse", {"mode": "cfm", "cfm": system_cfm,
                                              "ratio": 7, "lenFilter": "any",
                                              "style": bh_style})
            if not bh.get("error"):
                for line in bh["lines"]:
                    lines.append({**line, "quantity": qty})
                sizing.append({"calculator": bh["calculator"], "inputs": {
                    "mode": "cfm", "cfm": round(system_cfm), "ratio": 7,
                    "style": bh_style},
                    "formula": bh.get("formula", ""), "outputs": bh.get("outputs", []),
                    "warnings": bh.get("warnings", [])})
                open_items.extend(bh.get("warnings", []))
                model = next((o["value"] for o in bh.get("outputs", [])
                              if o["label"] == "MCE filter"), None)
                if model:
                    vessel = f'MCE {model} {bh.get("kind", "filter").lower()}'
        # With a baghouse the air is cleaned by the filter and the fan discharges
        # to atmosphere after it — no cyclone, and no fan line of its own: the
        # baghouse calculator already selected and priced the matched AirPro fan.
        have_baghouse = any(ln["name"].startswith(("Bin Vent", "Filter Receiver"))
                            for ln in lines)
        outstanding = ["Ductwork"]
        # The airlock under the filter (or cyclone) hopper is a buy-out. MCE's
        # standard mill-scale unit is the Airlanco FT-12; price it at MCE's own
        # buy-out divisor rather than listing it TBD.
        if air_swept and getattr(job, "air_pickup", None) == "venturi":
            # A venturi pickup and a drop down air pan are the same item in MCE's
            # book, so it prices off that mill's pan line and carries the book's name.
            v_model = (result or {}).get("model") or job.mill_model
            v_notes = list(_vendor.VENTURI_PICKUP_SCOPE) + [
                "Adaptor opens out to the duct diameter sized below"]
            priced_v = _pricing.venturi_price(v_model)
            if priced_v:
                v_price, v_basis = priced_v
                v_notes.append("Priced as the listed option on this mill")
                lines.append({
                    "name": "Drop Down Air Pan — venturi pickup arrangement",
                    "quantity": qty, "unitPrice": round(v_price, 2),
                    "description": "\n".join(v_notes)})
                open_items.append(f"Venturi pickup priced from the book: {v_basis}.")
            else:
                v_notes.append("Price from the fabrication estimate")
                lines.append({
                    "name": "Drop Down Air Pan — venturi pickup arrangement",
                    "quantity": qty, "unitPrice": 0, "needsPrice": True,
                    "description": "\n".join(v_notes)})
                open_items.append(
                    f'No drop down air pan price on file for {v_model or "this mill"} '
                    "— the book covers the XM-19/22/38/44 models. Get a shop estimate.")
        elif air_swept:
            pan = ["Drop-down air pan under the mill with structure and air pickup fitting"]
            if result and result.get("screen_area"):
                pan.append(
                    f'Sized on {result["screen_area"]:,} in² screen × {AIR_SWEPT_FACTOR:g} '
                    f"= {result['screen_area'] * AIR_SWEPT_FACTOR:,.0f} in² pan area")
            else:
                pan.append(f"Sized on {AIR_SWEPT_FACTOR:g} × the mill screen area, once the "
                           "mill is fixed")
            pan_model = (result or {}).get("model") or job.mill_model
            priced_pan = _vendor.air_pan_price(pan_model)
            pan += ["Air pickup fitting on the pan takes the ground product out to the "
                    "filter",
                    "Hinged for screen and hammer access without breaking the duct"]
            if priced_pan:
                pan_price, pan_basis = priced_pan
                pan.append("Priced as the listed option on this mill")
                lines.append({
                    "name": "Drop Down Air Pan", "quantity": qty,
                    "unitPrice": round(pan_price, 2),
                    "description": "\n".join(pan)})
                open_items.append(f"Drop-down air pan priced from the book: {pan_basis}.")
            else:
                pan.append("Price from the fabrication estimate")
                lines.append({
                    "name": "Drop Down Air Pan", "quantity": qty, "unitPrice": 0,
                    "needsPrice": True, "description": "\n".join(pan)})
                open_items.append(
                    f'No drop-down air pan price on file for {pan_model or "this mill"} '
                    f"— the price book covers the XM-19/22/38/44 models. Get a shop "
                    "estimate.")
        # On a VENTURI arrangement the product never lands on a pan or a screw: it
        # goes into the air at the mill and every pound of it comes back out
        # through this valve. So the airlock is sized on volume, not dropped in as
        # the standard drop-through. Under a bin vent it only passes collected
        # dust, and sizing it on the mill's throughput would be wrong.
        carries_product = venturi
        sized = None
        if carries_product and pph:
            density = (product or {}).get("bulkDensity")
            if density:
                sized = calculators.run("airlock", {
                    "rate": pph, "bulkDensity": density,
                    "fill": getattr(job, "airlock_fill", None) or "",
                    "rpm": getattr(job, "airlock_rpm", None) or "",
                    "service": "gravity",
                })
                if sized.get("error"):
                    sized = None

        al = _vendor.airlock()
        if sized and sized.get("selected"):
            pick = next(c for c in sized["candidates"]
                        if c["number"] == sized["selected"])
            req = sized["required"]
            lines.append({
                "name": f'Rotary Airlock — {pick["number"]}', "quantity": qty,
                "unitPrice": round(pick["sell"] or 0, 2), "sku": pick["number"],
                "needsPrice": not pick["sell"],
                "description": "\n".join([
                    f'Drop-through rotary valve, {pick["ft3PerRev"]:g} ft³ per '
                    f'revolution at {req["rpm"]:g} RPM',
                    f'Sized to pass {req["volumeFt3H"]:,.0f} ft³/h — '
                    f'{pph:,.0f} lb/h at {density:g} lb/ft³ and '
                    f'{req["fill"] * 100:.0f}% pocket fill',
                    "Mounts under the cyclone hopper" if want_cyclone
                    else "Mounts under the filter receiver hopper",
                    "Budgetary price — firm on receipt of a current vendor quote",
                ])})
            open_items.append(
                f'Airlock SIZED, not assumed: the venturi puts the whole '
                f'{pph:,.0f} lb/h through this valve, which at {density:g} lb/ft³ and '
                f'{req["fill"] * 100:.0f}% pocket fill needs '
                f'{req["ft3PerRev"]:.3f} ft³/rev at {req["rpm"]:g} RPM. '
                f'{pick["number"]} displaces {pick["ft3PerRev"]:g} ft³/rev '
                f'({(pick["headroom"] - 1) * 100:.0f}% headroom).')
            open_items += [n for n in sized.get("notes", []) if "carries" in n]
            # What the missing displacement is COSTING, in money, on this quote.
            standard = _vendor.airlock()
            if (standard and pick["number"] in _vendor.CERTIFIED_VALVES
                    and pick["sell"] and standard[1] < pick["sell"]):
                open_items.append(
                    f'That valve is ${pick["sell"] - standard[1]:,.0f} above the '
                    f"{standard[1] and standard[0]} MCE normally quotes, and it is only "
                    "in the scope because it is the one valve with a PUBLISHED "
                    f"displacement big enough. The standard {standard[0]} may well pass "
                    f'{req["volumeFt3H"]:,.0f} ft³/h — nobody can say, because the quote '
                    "on file gives its speed and motor but no ft³/rev. One question to "
                    "the vendor settles it, and if it fits, this line drops by that "
                    "much.")
            open_items += sized.get("warnings", [])
        elif sized:
            req = sized["required"]
            lines.append({
                "name": "Rotary Airlock — size and price TBD", "quantity": qty,
                "unitPrice": 0, "needsPrice": True,
                "description": "\n".join([
                    f'Drop-through rotary valve passing {req["volumeFt3H"]:,.0f} ft³/h',
                    f'{pph:,.0f} lb/h at {density:g} lb/ft³ and '
                    f'{req["fill"] * 100:.0f}% pocket fill',
                    "Mounts under the filter receiver hopper"])})
            open_items.append(
                f'Airlock not selected: the venturi puts {pph:,.0f} lb/h through it, '
                f'needing {req["ft3PerRev"]:.3f} ft³/rev at {req["rpm"]:g} RPM and '
                f'{req["fill"] * 100:.0f}% fill. No valve MCE has a published '
                "displacement for covers that — the vendor sizes it.")
            open_items += sized.get("warnings", [])
        elif al:
            # Model number and specification only — the vendor's name is internal.
            al_number, al_price, al_date, al_brand, al_source, al_desc = al
            lines.append({
                "name": f"Rotary Airlock — {al_number}", "quantity": qty,
                "unitPrice": round(al_price, 2), "sku": al_number,
                "description": "\n".join([
                    al_desc,
                    "Mounts under the cyclone hopper" if want_cyclone
                    else "Mounts under the dust filter hopper",
                    "Budgetary price — firm on receipt of a current vendor quote",
                ])})
            open_items.append(
                f"Airlock priced as {al_brand} {al_number} from {al_source} "
                f"({al_date}), marked up at "
                f"MCE's buy-out divisor {_vendor.BUYOUT_DIVISOR:g}. It is the standard "
                "mill-scale drop-through, not a certified valve. If the dust hazard "
                "analysis calls for NFPA 69 isolation, take the certified valve option — "
                "and settle its size, which is not the same as this one's.")
        else:
            outstanding.append("Airlock")
        if not have_baghouse:
            # No filter, so the air goes through a cyclone. MCE's cyclone
            # calculator sizes it off the same plenum airflow the mill produces;
            # it carries no price basis, so the line stays needsPrice.
            plenum_cfm = round(system_cfm) or None
            cyc = (calculators.run("cyclone", {"mode": "cfm", "cfm": plenum_cfm,
                                               "series": "mce", "wg": "3"})
                   if plenum_cfm else {"error": "no plenum airflow"})
            if cyc.get("error"):
                outstanding.insert(0, "Cyclone")
            else:
                for line in cyc["lines"]:
                    lines.append({**line, "quantity": qty})
                sizing.append({"calculator": cyc["calculator"], "inputs": {
                    "mode": "cfm", "cfm": plenum_cfm, "series": "mce", "wg": "3"},
                    "formula": cyc.get("formula", ""), "outputs": cyc.get("outputs", []),
                    "warnings": cyc.get("warnings", [])})
                vessel = f'MCE {cyc["matchSize"]} cyclone'
                open_items.extend(cyc.get("warnings", []))
                open_items.append(
                    f'Cyclone sized {cyc["matchSize"]} from the mill\'s '
                    f'{cyc["cfm"]:,} CFM plenum airflow at 3" WG. Price basis: '
                    f'{cyc["priceBasis"]}.')
            # With no filter there is no AirPro pairing to look the fan up from, so
            # MCE's own fan calculator selects the duty: density factor, brake HP,
            # motor, wheel and line size, plus the RFQ block that goes to AirPro.
            # The PRICE still comes back with the vendor's selection.
            fan_form = {"cfm": round(system_cfm), "sp": _vendor.FAN_STATIC_CYCLONE,
                        "temp": 70, "alt": 0, "service": "radial", "drive": "belt",
                        "material": "ms", "accDamper": "1", "accTrans": "1"}
            fanr = (calculators.run("fan", fan_form) if system_cfm
                    else {"error": "no system airflow"})
            if fanr.get("error"):
                outstanding.insert(0, "Fan")
            else:
                for line in fanr["lines"]:
                    lines.append({**line, "quantity": qty})
                sizing.append({"calculator": fanr["calculator"], "inputs": fan_form,
                               "formula": fanr.get("formula", ""),
                               "outputs": fanr.get("outputs", []),
                               "warnings": fanr.get("warnings", [])})
                open_items.extend(fanr.get("warnings", []))
                open_items.append(
                    f'Fan sized by MCE\'s own calculator at {fanr["cfm"]:,} ACFM and '
                    f'{_vendor.FAN_STATIC_CYCLONE:g}" WC — {fanr["bhp"]:,.1f} BHP, '
                    f'{fanr["motorHp"]:g} HP motor, {fanr["lineDiameter"]}" line. The '
                    f'static is the calculator\'s own default for cyclone exhaust, not '
                    "a layout figure: confirm it against the real duct run, the cyclone "
                    "drop and the elbows before the RFQ goes out. The price comes back "
                    "with AirPro's selection.")
                rfq_text = fanr.get("rfq")
        # Ductwork is sized from the same system airflow as everything else, but the
        # run length, the fittings and whether it vents to atmosphere all come out
        # of the site layout, so it is quoted on request rather than guessed at.
        have_duct_hood = False
        if "Ductwork" in outstanding:
            outstanding.remove("Ductwork")
            plenum_cfm = round(system_cfm) or None
            dk = (calculators.run("duct", {"mode": "dia", "cfm": plenum_cfm,
                                           "velocity": DUCT_VELOCITY_FPM})
                  if plenum_cfm else {"error": "no plenum airflow"})
            if dk.get("error"):
                desc = ["Ductwork for the mill air-relief system.",
                        "Quoted on request once the site layout fixes the run and fittings."]
            else:
                desc = [f'{dk["diameter"]}" dia duct at {DUCT_VELOCITY_FPM:,} FPM conveying '
                        f'velocity on {dk["cfm"]:,.0f} CFM '
                        f'({dk["minDiameter"]:.2f}" minimum, rounded up to the next even inch)']
                sizing.append({"calculator": dk["calculator"], "inputs": {
                    "mode": "dia", "cfm": plenum_cfm, "velocity": DUCT_VELOCITY_FPM},
                    "formula": dk.get("formula", ""), "outputs": dk.get("outputs", []),
                    "warnings": dk.get("warnings", [])})
            # A run the rep actually stated becomes a bill of material, which is what a
            # duct vendor needs to quote from — and what prices itself the moment a
            # price list is on file.
            run_ft = getattr(job, "duct_run_ft", None)
            elbows = int(getattr(job, "duct_elbows", None) or 0)
            priced = None
            if run_ft or elbows:
                bom = []
                if run_ft:
                    bom.append(f"{run_ft:g} ft of straight run")
                if elbows:
                    bom.append(f"{elbows} × 90° segmented elbow")
                desc.append("Bill of material: " + ", ".join(bom)
                            + (", plus hangers, supports and the bolted flange joints"))
                if not dk.get("error"):
                    duct_service = (getattr(job, "duct_service", None)
                                    or _vendor.DUCT_DEFAULT_SERVICE)
                    priced = _vendor.duct_package(
                        dk["diameter"], run_ft or 0, elbows,
                        service=duct_service,
                        gauge=getattr(job, "duct_gauge", None) or None,
                        sweep_elbows=bool(getattr(job, "duct_sweep_elbows", False)),
                        to_atmosphere=True, quantity=qty)
            else:
                desc.append("Straight run, elbows, transitions and supports to suit the "
                            "layout")
            desc.append("May vent to atmosphere depending on the arrangement")
            if priced:
                desc = [d for d in desc if not d.startswith("Bill of material")]
                desc.append(_vendor.DUCT_STANDARD_PACKAGE)
                for item in priced["items"]:
                    desc.append(f'  {item["quantity"]:g} × {item["name"]}')
                lines.append({
                    "name": f'Ductwork — {priced["diameter"]}" dia', "quantity": qty,
                    "unitPrice": round(priced["total"] / max(qty, 1), 2),
                    "budgetPrice": True, "description": "\n".join(desc)})
                # a question the rep has to answer goes to the top, with the
                # ambiguities, not buried among the pricing provenance
                open_items[:0] = priced["questions"]
                open_items.append(f'Ductwork priced from {priced["basis"]}.')
                open_items += priced["notes"]
                open_items += priced["warnings"]
                have_duct_hood = True
            else:
                desc.append("Priced upon request once the layout is determined")
                lines.append({
                    "name": "Ductwork — priced upon request", "quantity": qty,
                    "unitPrice": 0, "needsPrice": True, "description": "\n".join(desc)})
                if run_ft or elbows:
                    open_items.append(
                        f'Ductwork is quantified but not priced: '
                        + ", ".join(bom)
                        + (f' of {dk["diameter"]}" dia duct' if not dk.get("error") else "")
                        + ". " + _vendor.DUCT_PRICE_NOTE)
        for item in outstanding:
            lines.append({
                "name": f"{item} — size and price TBD", "quantity": qty,
                "unitPrice": 0, "needsPrice": True,
                "description": (
                    f"{item} for the mill air-relief system. MCE has no calculator for this "
                    "item yet — engineering to size and price, or quote it by others.")})
        if have_baghouse:
            # Two separate questions, and conflating them once made a quote WITH a
            # filter receiver announce that a cyclone had been substituted: whether
            # MCE supplies the discharge furniture, and which air system was built.
            if not have_duct_hood:
                by_others.insert(0, "Stack and weather cap at the fan discharge")
            open_items.append(
                f'Air system requested: {"filter receiver" if want_receiver else "bin vent"} '
                "sized from the mill screen area with its "
                "matched AirPro fan, discharging to atmosphere after the filter — no cyclone. "
                + ("Ductwork is priced from the duct catalog off that same airflow."
                   if have_duct_hood else
                   "Ductwork is sized from the same airflow but priced on request — the "
                   "run, the fittings and whether it vents to atmosphere all come out of "
                   "the site layout."))
        else:
            open_items.append(
                ("Air system requested with a cyclone rather than a filter, as the rep "
                 "wrote it."
                 if want_cyclone else
                 "Air system requested but no baghouse could be sized, so the quote shows "
                 "a cyclone instead — confirm that is what the customer wants.")
                + " With no filter to select a fan against, MCE's own fan calculator "
                  "sizes the duty and the line carries the RFQ; the price comes from "
                  "MCE's XF fan line once that calculator is in.")
    else:
        by_others.insert(0, "Air-relief system for the mill — fans, dust filters, ducting, "
                            "airlocks and explosion protection")

    if job.include_magnet or (job.feeder and job.feeder.magnet_clean):
        by_others.append("Compressed air to the magnet adapter (air cylinders)")

    for extra in job.other_items or []:
        lines.append({"name": f"{extra} — price TBD", "quantity": qty, "unitPrice": 0,
                      "needsPrice": True,
                      "description": f'Requested as "{extra}". Not sized or priced by any MCE '
                                     "calculator — engineering to confirm scope and price."})
        open_items.append(f'"{extra}" was requested but has no calculator — priced at zero '
                          "pending engineering.")

    # --- options and adders -----------------------------------------------------
    # Only alternatives MCE has a real price for, or a real quote pending. An option
    # nobody can price is not an option, it is a conversation.
    options = []
    # --- convert to air-swept: the pickup fitting and a filter receiver -----------
    # A plain-plenum mill relieves air through the plenum and discharges its product
    # down a screw. Air-swept takes the product out through the air instead, which
    # means a drop-down pan with an air pickup fitting, 1.25x the airflow, and a
    # filter with a HOPPER to drop the product out. Every one of those is already
    # priced somewhere in this file, so the option carries a real net adder rather
    # than "price on request".
    filter_line = next((l for l in lines
                        if l["name"].startswith(("Bin Vent", "Filter Receiver"))), None)
    fan_line = next((l for l in lines if l["name"].startswith("Fan —")), None)
    screen_area = (result or {}).get("screen_area")
    if job.include_air_system and not air_swept and filter_line and screen_area:
        swept_cfm = screen_area * AIR_SWEPT_FACTOR * MILL_CFM_PER_IN2
        swept = calculators.run("baghouse", {"mode": "cfm", "cfm": swept_cfm,
                                             "ratio": 7, "lenFilter": "any",
                                             "style": "receiver"})
        new_filter = next((l for l in swept.get("lines", [])
                           if l["name"].startswith("Filter Receiver")), None)
        new_fan = next((l for l in swept.get("lines", []) if l["name"].startswith("Fan")),
                       None)
        priced_pan = _vendor.air_pan_price((result or {}).get("model") or job.mill_model)
        if new_filter and priced_pan:
            pan_price, pan_basis = priced_pan
            filter_delta = new_filter["unitPrice"] - filter_line["unitPrice"]
            fan_delta = ((new_fan["unitPrice"] - fan_line["unitPrice"])
                         if new_fan and fan_line else 0.0)
            adder = pan_price + filter_delta + fan_delta
            notes = [
                f'Drop down air pan with air pickup fitting under the mill, sized on '
                f'{screen_area:,} in² × {AIR_SWEPT_FACTOR:g} = '
                f'{screen_area * AIR_SWEPT_FACTOR:,.0f} in² pan area — {money(pan_price)}',
                f'{new_filter["name"]} in place of the {filter_line["name"]} in the scope '
                f'above — {money(filter_delta)}',
            ]
            if fan_delta:
                notes.append(f'{new_fan["name"]} in place of the {fan_line["name"]} — '
                             f"{money(fan_delta)}")
            elif new_fan:
                notes.append("Fan selection is unchanged — the same unit covers the "
                             "higher airflow")
            notes += [
                f'System airflow rises from {system_cfm:,.0f} to {swept_cfm:,.0f} CFM '
                f'({screen_area:,} in² × {AIR_SWEPT_FACTOR:g} air-swept pan × '
                f"{MILL_CFM_PER_IN2} CFM/in²)",
                "The filter gains a hopper because the ground product is carried over "
                "with the air and has to drop out of it — the airlock in the scope above "
                "mounts under that hopper",
                "Ductwork, supports and the discharge arrangement follow the layout, as "
                "in the scope above",
            ]
            options.append({
                "ref": chr(ord("A") + len(options)), "quantity": qty,
                "unitPrice": round(adder, 2), "budgetPrice": True,
                "name": "Air-swept conversion — air pickup fitting and filter receiver",
                "description": "\n".join(notes)})
            open_items.append(
                f"Air-swept conversion offered as a net adder of {money(adder)}: "
                f'{money(pan_price)} pan ({pan_basis}) plus {money(filter_delta)} to step '
                f'the {filter_line["name"].split(" — ")[-1]} up to the '
                f'{new_filter["name"].split(" — ")[-1]} receiver at {swept_cfm:,.0f} CFM'
                + (f", plus {money(fan_delta)} on the fan" if fan_delta else "") + ".")

    airlock_line = next((l for l in lines if l["name"].startswith("Rotary Airlock")), None)
    replacing = airlock_line["sku"] if airlock_line else None
    if getattr(job, "combustible_dust", False):
        # The rep said combustible. That is the whole protection package: NFPA 69
        # isolation, NFPA 68 venting, and the burst switch off the vent — built in
        # calculators/nfpa.py, which prices the isolation as a range and the venting
        # not at all, because the vent area comes from a dust hazard analysis.
        _added, dust_notes = nfpa.protection(
            options, quantity=qty, material=job.product_as_written, vessel=vessel,
            replacing=replacing, indoors=getattr(job, "indoor_install", None))
        open_items.extend(dust_notes)
    elif airlock_line and replacing in _vendor.CERTIFIED_VALVES:
        # The valve already IN the scope is a certified one — offering a certified
        # valve as an alternative to itself reads as nonsense on a proposal, and
        # the only one MCE has a price for is SMALLER than this duty needs.
        open_items.append(
            f"The airlock in the scope ({replacing}) is already an ATEX EN 15089 / "
            "NFPA 69 certified valve, so no separate isolation option is offered. It "
            "was selected on displacement, not on certification — it is simply the "
            "only valve MCE has a published ft³/rev for that covers this duty. If the "
            "dust hazard analysis does call for isolation, this valve already answers "
            "it; if it does not, see the note about the standard valve's displacement.")
    elif airlock_line:
        # Nobody said combustible, but the certified valve is still the alternative a
        # dust hazard assessment would call for, and MCE has real prices for two of
        # them — different SIZES, so it goes out as a range with the selection called
        # out rather than as a drop-in swap for the standard valve.
        iso = nfpa.isolation_option(options, quantity=qty, replacing=replacing)
        if iso:
            options.append(iso)
            lo, hi, source = _vendor.certified_valve_range()
            scope_priced = not airlock_line.get("needsPrice")
            open_items.append(
                f'Certified valve offered as an option, priced from the 10" VDL HT250 on '
                f'High Tech Duct Werks estimate 7659. It is a 10" valve and the '
                f"{replacing} in the scope is larger, so "
                + ("it prices BELOW the standard airlock — do not read that as a credit. "
                   if scope_priced else
                   "the two are not comparable; the scope valve has no price on file "
                   "yet, so this option cannot be read as an adder or a credit until it "
                   "does. ")
                + "Larger certified valves on file "
                f"run {money(lo)}–{money(hi)} ({source}); settle the size against the "
                "duty before this goes out.")

    if motor or job.motor_hp:
        hp_for_opt = job.motor_hp or _hp_number(motor)
        pending = _vendor.MOTOR_ALTERNATE_PENDING.get(int(hp_for_opt or 0))
        if pending:
            options.append({
                "ref": chr(ord("A") + len(options)),
                "name": f"Alternate main drive motor — {motor or f'{job.motor_hp:g} HP'}",
                "quantity": qty, "needsPrice": True,
                "description": "\n".join([
                    pending.split(",")[0].strip().capitalize(),
                    "Same rating, mounting and alignment as the motor in the net items below",
                    "Price on request",
                ])})

    # --- main drive motor, priced net like MCE's own proposals -------------------
    net_items = []
    if motor or job.motor_hp:
        hp = motor or f"{job.motor_hp:g} HP"
        hp_num = job.motor_hp or _hp_number(motor)
        mq = _vendor.motor(hp_num)
        notes = [f"{hp}, 1800 RPM, 460 V/3/60, TEFC premium efficiency, 1.15 SF",
                 "Mounted, aligned and guarded on the mill at MCE",
                 "Priced net"]
        if mq:
            # Model number on the line; the make and the cost basis stay internal.
            m_model, m_price, m_date, m_make, m_source = mq
            notes.insert(1, f"Model {m_model}")
            net_items.append({
                "name": f"Main Drive Motor — {hp}", "quantity": qty,
                "unitPrice": round(m_price, 2), "sku": m_model,
                "description": "\n".join(notes)})
            open_items.append(
                f"Main drive motor priced as {m_make} {m_model} from {m_source} "
                f"({m_date}), marked up at MCE's buy-out divisor "
                f"{_vendor.BUYOUT_DIVISOR:g}."
                + (f" {_vendor.MOTOR_ALTERNATE_PENDING[int(hp_num)]} — compare before "
                   "release." if int(hp_num or 0) in _vendor.MOTOR_ALTERNATE_PENDING else ""))
        else:
            notes.append("Price from the current motor quotation — confirm make and "
                         "availability")
            net_items.append({
                "name": f"Main Drive Motor — {hp}", "quantity": qty, "unitPrice": 0,
                "needsPrice": True, "description": "\n".join(notes)})
            open_items.append(
                f"Main drive motor ({hp}) is unpriced — MCE has no cost on file at that "
                "horsepower. Add the current motor quotation, or the customer may supply "
                "and ship motors to MCE.")

    title_model = out.get("Mill") or job.mill_model or "Hammermill"
    product_label = product["name"] if product else (job.product_as_written or "")
    name = f"{title_model} Grinding System"
    if qty > 1:
        name = f"{title_model} Grinding System ({qty} Mills)"
    if product_label:
        name += f" — {product_label}"

    validity = _validity(today)
    quote = {
        "name": name[:255],
        "quoteNumber": quote_number(company, today),
        "status": "DRAFT",
        "project": f"{product_label} grinding line" if product_label else "",
        "customer": {"company": company, "contact": job.customer_contact or "",
                     "email": "", "phone": "", "street1": "", "street2": "",
                     "city": "", "state": "", "postcode": "", "country": ""},
        "expirationDate": validity.isoformat(),
        "preparedBy": "JASON_SHIPLEY",
        "comments": _cover(job, out, qty, product_label),
        "terms": TERMS,
        "amount": "",
        "lines": lines,
        "netItems": net_items,
        "designBasis": design,
        "byOthers": by_others,
        "schedule": render_ctx.schedule_with_delivery(delivery_weeks),
        "options": options,
        "openItems": open_items,
        "deliveryWeeks": delivery_weeks or "",
        "designBasisNote": design_basis_note,
        "basis": basis_line,
        "validity": render_ctx.VALIDITY,
        "fob": render_ctx.FOB,
        "sizing": sizing,
        "sourceRequest": None,
    }
    _vendor.budgetary_pass(quote["lines"], quote["options"], quote["netItems"])
    return quote


def _cover(job, out, qty, product_label):
    mill = out.get("Mill") or job.mill_model or "hammermill"
    who = job.customer_company or "you"
    bits = [f"Midwest Custom Engineering is pleased to quote "
            f"{'one' if qty == 1 else qty} {mill} extra-heavy-duty hammer mill"
            f"{'' if qty == 1 else 's'}"]
    extras = []
    if job.feeder and (job.feeder.cup_type or job.feeder.rows or job.feeder.diameter_in):
        extras.append("rotary feeder")
    if job.include_plenum:
        extras.append("plenum chamber")
    if job.include_screw:
        extras.append("discharge screw")
    if job.include_air_system:
        extras.append("air system")
    if extras:
        bits.append("with " + ", ".join(extras[:-1]) + (" and " if len(extras) > 1 else "")
                    + extras[-1])
    if product_label:
        bits.append(f"for grinding {product_label.lower()}")
    if out.get("Motor size"):
        bits.append(f"at {out.get('Motor size')}")
    return (" ".join(bits) + f" for {who}. "
            "This proposal is a draft for internal review — items shown in orange need MCE "
            "input before it is released to the customer.")
