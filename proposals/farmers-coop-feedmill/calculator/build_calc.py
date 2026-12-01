# Feed mill payback calculator (pellets and cubes) for Farmers Cooperative
import sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.workbook.properties import CalcProperties
OUT = sys.argv[1]
wb = Workbook()
DARK = PatternFill("solid", fgColor="2B2B2B"); YEL = PatternFill("solid", fgColor="FFF2CC"); RES = PatternFill("solid", fgColor="FFE5D4"); GREY = PatternFill("solid", fgColor="F2F2F2")
HF = Font(bold=True, color="FFFFFF", size=10); INF = Font(color="0000FF", size=10); LBL = Font(color="1A1A1A", size=10); NOTE = Font(color="575D5E", size=9, italic=True)
BIG = Font(bold=True, color="C24E00", size=12); BOLD = Font(bold=True, size=10)
USD = '$#,##0;($#,##0);"-"'; USD2 = '$#,##0.00;($#,##0.00);"-"'; PCT = '0.0%'; NUM = '#,##0'; thin = Side(style="thin", color="DDDDDD")
def hdr(ws, r, text, ncol=8):
    for c in range(1, ncol + 1): ws.cell(r, c).fill = DARK
    ws.cell(r, 1, text).font = HF
def inp(ws, r, label, val, fmt, note="", col=2):
    ws.cell(r, 1, label).font = LBL
    c = ws.cell(r, col, val); c.font = INF; c.fill = YEL; c.number_format = fmt
    if note: ws.cell(r, col + 1, note).font = NOTE

# ---------------- Formulations ----------------
F = wb.active; F.title = "Formulations"
F.column_dimensions["A"].width = 30; F.column_dimensions["B"].width = 12
for col in "CDEFG": F.column_dimensions[col].width = 13
F["A1"] = "ESTIMATED FORMULATIONS AND INGREDIENT COST"; F["A1"].font = Font(bold=True, size=13)
F["A2"] = "Illustrative formulas for budgeting (percent as fed). Enter your own ingredient prices (yellow). A nutritionist sets the final formulas."; F["A2"].font = NOTE
prods = ["20% range cube", "16% creep pellet", "16% layer pellet", "14% economy pellet", "Base pellet (textured feed)"]
r = 4
hdr(F, r, "INGREDIENT", 7); F.cell(r, 2, "$/TON").font = HF
for j, p in enumerate(prods): F.cell(r, 3 + j, p).font = HF; F.cell(r, 3 + j).alignment = Alignment(wrap_text=True)
F.row_dimensions[r].height = 30
ing = [  # name, $/ton, cube, creep, layer, econ, base
 ("Ground corn", 175, 2, 40, 58, 15, 0),
 ("Soybean meal 48%", 340, 8, 18, 24, 0, 30),
 ("Wheat middlings", 150, 40, 20, 0, 35, 20),
 ("Distillers grains (DDGS)", 190, 20, 4.5, 4.7, 15, 30),
 ("Soybean hulls", 140, 19, 10, 0, 25, 0),
 ("Rice bran", 150, 0, 0, 0, 2.5, 0),
 ("Cane molasses", 240, 5, 4, 0, 4, 3),
 ("Calcium carbonate (limestone)", 60, 2, 1.5, 9, 2, 8),
 ("Salt", 120, 1, 0.5, 0.3, 1, 4),
 ("Dicalcium phosphate", 850, 1.5, 1, 1.5, 0, 3),
 ("Urea, feed grade", 550, 1, 0, 0, 0, 0),
 ("Fat, animal or vegetable", 1000, 0, 0, 2, 0, 0),
 ("Vitamin and trace mineral premix", 1500, 0.5, 0.5, 0.5, 0.5, 2),
]
first = r + 1
for i, row in enumerate(ing):
    rr = first + i
    F.cell(rr, 1, row[0]).font = LBL
    c = F.cell(rr, 2, row[1]); c.font = INF; c.fill = YEL; c.number_format = USD
    for j in range(5):
        c = F.cell(rr, 3 + j, row[2 + j]); c.font = INF; c.fill = YEL; c.number_format = '0.0'
last = first + len(ing) - 1
tr = last + 1
F.cell(tr, 1, "Total (should be 100%)").font = BOLD
for j in range(5):
    col = "CDEFG"[j]; F.cell(tr, 3 + j, f"=SUM({col}{first}:{col}{last})").number_format = '0.0'
cr = tr + 1
F.cell(cr, 1, "Ingredient cost, $/ton").font = BOLD
for j in range(5):
    col = "CDEFG"[j]
    c = F.cell(cr, 3 + j, f"=IFERROR(SUMPRODUCT($B${first}:$B${last},{col}{first}:{col}{last})/{col}{tr},0)"); c.number_format = USD2; c.font = BOLD; c.fill = GREY
INGROW = cr

# ---------------- Payback ----------------
P = wb.create_sheet("Payback", 0)
for col, w in zip("ABCDEFGH", [44, 16, 16, 16, 16, 16, 16, 12]): P.column_dimensions[col].width = w
P["A1"] = "FEED MILL PAYBACK CALCULATOR: PELLETS AND CUBES"; P["A1"].font = Font(bold=True, size=14)
P["A2"] = "Farmers Cooperative · Van Buren, AR · Midwest Custom Engineering budget summary MCE-B-2611-FCO-FM-R0"; P["A2"].font = NOTE
P["A3"] = "Enter your numbers in the yellow cells (blue text). Everything else calculates. Ingredient prices and formulas are on the Formulations tab."; P["A3"].font = NOTE
r = 5; hdr(P, r, "INVESTMENT")
inp(P, 6, "MCE equipment and services ($)", 4885060, USD, "Option 1, one line: $4,885,060 · Option 2, two lines: $6,384,435 · Option 3 phase 1: $5,010,010")
inp(P, 7, "Building, installation and work by others ($)", 7280000, USD, "Budget summary midpoint for Option 1 incl. contingency. Enter your contractor numbers")
P["A8"] = "Total investment ($)"; P["A8"].font = BOLD; P["B8"] = "=B6+B7"; P["B8"].number_format = USD; P["B8"].font = BOLD

hdr(P, 10, "OPERATING INPUTS")
inp(P, 11, "Operators on the mill", 6, NUM, "Both shifts combined, full time")
inp(P, 12, "Loaded labor rate ($/hr)", 28, USD2, "Wages plus benefits")
inp(P, 13, "Hours per operator per year", 2080, NUM)
inp(P, 14, "Electric power ($/ton pelleted)", 3.50, USD2, "About 35-40 kWh/ton for grinding and pelleting")
inp(P, 15, "Steam, natural gas ($/ton pelleted)", 2.50, USD2, "About 4% steam on the conditioner")
inp(P, 16, "Die and roll wear ($/ton pelleted)", 2.00, USD2)
inp(P, 17, "Electric power, sweet and textured feed ($/ton)", 1.50, USD2, "Mixing, conveying and bagging only")
inp(P, 18, "Bag, 50 lb ($/bag)", 0.75, USD2, "40 bags per ton")
inp(P, 19, "Maintenance (% of MCE price per year)", 0.03, PCT)
inp(P, 20, "Sallisaw conversion cost today ($/ton)", 55, USD2, "Your current labor, power, repairs and overhead per ton at Sallisaw")

hdr(P, 22, "VOLUME AND PRICES")
heads = ["Tons per year", "Bagged share", "Selling price or current buy price ($/ton)", "Cost to make ($/ton)", "Margin or savings ($/ton)", "Annual benefit ($)"]
for j, h in enumerate(heads):
    c = P.cell(22, 2 + j, h); c.font = HF; c.alignment = Alignment(wrap_text=True)
P.row_dimensions[22].height = 42
prow = [("20% range cube (new)", 4000, 0.8, 450, "C"),
        ("16% creep pellet (new)", 2500, 1.0, 520, "D"),
        ("16% layer pellet (new)", 1500, 1.0, 560, "E"),
        ("14% economy pellet (new)", 4500, 0.7, 400, "F"),
        ("Base pellet you buy today (make instead)", 1500, 0.0, 430, "G")]
P["A23"].value = None
for i, (name, t, bag, price, fcol) in enumerate(prow):
    rr = 23 + i
    P.cell(rr, 1, name).font = LBL
    for j, (v, fmt) in enumerate([(t, NUM), (bag, '0%'), (price, USD2)]):
        c = P.cell(rr, 2 + j, v); c.font = INF; c.fill = YEL; c.number_format = fmt
    # cost to make: ingredients + bags + labor + pellet energy/steam/die + maintenance
    P.cell(rr, 5, f"=Formulations!{fcol}{INGROW}+C{rr}*40*$B$18+$B$37+$B$14+$B$15+$B$16+$B$38").number_format = USD2
    P.cell(rr, 6, f"=D{rr}-E{rr}").number_format = USD2
    P.cell(rr, 7, f"=B{rr}*F{rr}").number_format = USD
P["A28"] = "Sweet and textured feed moved from Sallisaw"; P["A28"].font = LBL
c = P["B28"]; c.value = 8000; c.font = INF; c.fill = YEL; c.number_format = NUM
P["C28"] = "n/a"; P["D28"] = "Sallisaw cost:"; P["D28"].font = NOTE
P["E28"] = "=$B$37+$B$17+$B$38"; P["E28"].number_format = USD2
P["F28"] = "=B20-E28"; P["F28"].number_format = USD2
P["G28"] = "=B28*F28"; P["G28"].number_format = USD
P["A29"] = "Toll milling (optional)"; P["A29"].font = LBL
c = P["B29"]; c.value = 0; c.font = INF; c.fill = YEL; c.number_format = NUM
c = P["D29"]; c.value = 35; c.font = INF; c.fill = YEL; c.number_format = USD2
P["E29"] = "=$B$37+$B$14+$B$15+$B$16+$B$38"; P["E29"].number_format = USD2
P["F29"] = "=D29-E29"; P["F29"].number_format = USD2
P["G29"] = "=B29*F29"; P["G29"].number_format = USD
P["H29"] = "Toll fee $/ton; ingredients by customer"; P["H29"].font = NOTE
P["A30"] = "Total"; P["A30"].font = BOLD
P["B30"] = "=SUM(B23:B29)"; P["B30"].number_format = NUM; P["B30"].font = BOLD
P["G30"] = "=SUM(G23:G29)"; P["G30"].number_format = USD; P["G30"].font = BOLD
P["A31"] = "Cost to make includes ingredients, bags, labor, energy, steam, die wear and maintenance. Margin on new products is selling price less cost to make."; P["A31"].font = NOTE

hdr(P, 33, "PER-TON CONVERSION COSTS (CALCULATED)")
P["A34"] = "Annual labor cost ($)"; P["B34"] = "=B11*B12*B13"; P["B34"].number_format = USD
P["A35"] = "Annual maintenance ($)"; P["B35"] = "=B6*B19"; P["B35"].number_format = USD
P["A36"] = "Total mill tons per year"; P["B36"] = "=B30"; P["B36"].number_format = NUM
P["A37"] = "Labor ($/ton)"; P["B37"] = "=IFERROR(B34/B36,0)"; P["B37"].number_format = USD2
P["A38"] = "Maintenance ($/ton)"; P["B38"] = "=IFERROR(B35/B36,0)"; P["B38"].number_format = USD2

hdr(P, 40, "PAYBACK")
rows = [("Annual benefit ($)", "=G30", USD), ("Simple payback on MCE equipment only (months)", '=IF(B41>0,12*B6/B41,"No payback")', '0.0'),
        ("Simple payback on total investment (months)", '=IF(B41>0,12*B8/B41,"No payback")', '0.0'),
        ("5-year net, total investment ($)", "=5*B41-B8", USD), ("10-year net, total investment ($)", "=10*B41-B8", USD)]
for i, (l, f, fmt) in enumerate(rows):
    rr = 41 + i; P.cell(rr, 1, l).font = BOLD
    c = P.cell(rr, 2, f); c.number_format = fmt; c.font = BIG if i in (1, 2) else BOLD; c.fill = RES if i in (1, 2) else PatternFill()
P["A47"] = "Payback uses annual averages. It excludes working capital, financing, depreciation and taxes."; P["A47"].font = NOTE

# ---------------- Notes ----------------
N = wb.create_sheet("Notes"); N.column_dimensions["A"].width = 115
notes = ["This calculator is a budgeting tool prepared by Midwest Custom Engineering, Inc. for Farmers Cooperative.",
 "Investment defaults come from budget summary MCE-B-2611-FCO-FM-R0 (Option 1, one pellet line). Work by others is the midpoint of MCE planning allowances, not quotes.",
 "Formulations are illustrative, built to typical guaranteed analyses. A nutritionist sets the final formulas during FEED.",
 "Ingredient prices are delivered estimates for December 2026. Replace them with your own purchase prices.",
 "Selling prices are placeholders for your net price per ton after dealer margin. Base pellet price is what you pay an outside supplier today.",
 "New products are valued at margin over cost to make. Sweet and textured feed moved from Sallisaw is valued at the conversion cost saved.",
 "Two pellet lines: enter $6,384,435 for MCE equipment, the matching by-others number, and the added tons.",
 "Questions: Jason Shipley, President · jason@usemce.com · 772-200-4060 · cell 620-200-9109"]
for i, t in enumerate(notes): N.cell(2 + i, 1, t).alignment = Alignment(wrap_text=True)
wb.calculation = CalcProperties(fullCalcOnLoad=True)
wb.save(OUT)
print("saved", OUT)
