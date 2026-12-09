# MCE's equipment vendors

Collected from MCE's mail (Dec 2026). The **name** is the one to use in a file
name, which is always the manufacturer, even when a rep sends the quote. Add a
vendor here, and to `VENDORS` in `apps-script/Code.gs`, when MCE starts buying
from a new one.

| Name in the file | Sends from | Makes / quotes | Quote number looks like |
|---|---|---|---|
| Prater | praterindustries.com, **prairiestatesind.com** (rep: Prairie States, Jeff Mahurin) | rotary airlocks (PAV, BAV), mills | `KT100126082900`, sometimes `rev2` |
| AirPro | airprofan.com, **dynamicairsolutions.us** (rep: Dynamic Air Solutions) | fans | `Q117935R1` |
| NEMO Feed | nemofeed.com | cyclones (HE), certified valves (EMVDL), filters | date-based, `20260428` |
| LETEK | letekdcg.com | cyclones, dust collection | `MCE-Q-2609-LETEK-R2` |
| Airlanco | airlanco.com | filter receivers, baghouses, airlocks (FT) | `024350` |
| Boss Products | bossproductsamerica.com | explosion vents, isolation (**confidential pricing**) | `Q-…` |
| SCC | screwconveyor.com (Screw Conveyor Corp.) | screw conveyors | `H51980CK`, `H47375MJ` |
| Kice | kice.com | airlocks, cyclones, fans | `172777` |
| Nolin | nolinmilling.com | spouting and duct | order or quote number |
| Lambton | lambtonconveyor.com | conveyors, bucket elevators | `Q26-0323` |
| 4B | go4b.com | hazard monitoring, elevator parts | quote number |
| Universal Industries | universalindustries.com | bucket elevators | quote number |
| American Fabric Filter | americanfabricfilter.com | filter bags | quote number |
| JL Components | jlcomponents.com | components | quote number |
| Rapat | rapat.com | belting | quote number |
| Renold | renold.com | chain, couplings, drives | quote number |
| WorldWide Electric | worldwideelectric.com | motors | quote number |
| Baghouse.com | baghouse.com | filter bags, baghouse parts | quote number |

## Not vendors, so don't save their quotes
Customers, dealers, contractors and partners whose mail may say "quote":
- RJ Tide (rjtide.com)
- W.D. Patterson (wdpatterson.com)
- T. Sargent (tsargent.com)
- AgGrowth (aggrowth.com)
- Chlorum (chlorumusa.com)
- Traeger (traeger.com)
- HET Levelland (hetlevelland.com)
- Darling (darlingii.com)
- SW Mill (swmill.com). They send MCE requests for quotes on replacement hammers.
  Their "RFQ" emails are a customer asking MCE for a price, not a vendor quoting
  MCE.

Also insurance and software senders.

A quote **from NEMO Feed forwarded through RJ Tide** is still NEMO Feed's quote.
What decides it is who priced the equipment, not who forwarded it.

## Quote-number patterns
- Prater: `KT` followed by 12 digits, sometimes followed by `rev2` or `rev3`.
- AirPro: `Q` followed by 5–7 digits, sometimes with `R1`.
- SCC: `H` followed by 5 digits and 2 letters.
- Generic: `Quote #`, `Quotation No.`, `Estimate`, or `Est` followed by digits,
  or `Q-` or `Q` followed by digits.
- No number: use `noQuote`, and add the email date.
