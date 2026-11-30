# Customer-facing budget summary generator. Run from proposals/farmers-coop-feedmill
import json
from collections import OrderedDict
def totals(fn):
    g={}; exec(open(fn).read(), g)
    sec=OrderedDict()
    for it in g['I']: sec[it['sec']]=sec.get(it['sec'],0)+it['sell']
    return sec
one=totals('fm_items.py'); two=totals('fm_items_2line.py')
PROV=124950  # Phase 1 provisions for line 2
T1=sum(one.values()); T2=sum(two.values()); L2=T2-T1
def m(x): return f"${x:,.0f}"
def mm(x): return f"${x/1e6:.2f}M"
own1=[("Process building and bagged-goods warehouse, pre-engineered metal",1500000,2300000),
("Foundations and concrete: bin pads, receiving pit, loadout, batching tower, slabs",600000,950000),
("Site work, paving, drainage and truck route",350000,600000),
("Mechanical installation, millwright, bin erection and crane",1250000,1450000),
("Electrical installation and power service",700000,1000000),
("Rail spur and molasses rail unloading, if needed at the selected site",250000,600000),
("Freight on equipment",150000,200000),
("Permits, civil and structural engineering, geotechnical, dust hazard analysis, fire protection",150000,300000)]
own2=[("Process building and bagged-goods warehouse, pre-engineered metal",1600000,2400000),
("Foundations and concrete: bin pads, receiving pit, loadout, batching tower, slabs",700000,1100000),
("Site work, paving, drainage and truck route",350000,600000),
("Mechanical installation, millwright, bin erection and crane",1600000,1900000),
("Electrical installation and power service",800000,1200000),
("Rail spur and molasses rail unloading, if needed at the selected site",250000,600000),
("Freight on equipment",175000,250000),
("Permits, civil and structural engineering, geotechnical, dust hazard analysis, fire protection",150000,300000)]
o1l=sum(a for _,a,_ in own1); o1h=sum(b for _,_,b in own1)
o2l=sum(a for _,a,_ in own2); o2h=sum(b for _,_,b in own2)
P1=T1+PROV; opl,oph=o1l+150000,o1h+150000
def inst(t,l,h): return round((t+l)*1.1,-4), round((t+h)*1.1,-4)
i1=inst(T1,o1l,o1h); i2=inst(T2,o2l,o2h); ip=inst(P1,opl,oph)
names={"A. Receiving and bulk storage":"Receiving and bulk storage","B. Grinding":"Grinding","C. Batching, micro and mixing":"Batching, micro ingredients and mixing",
"D. Pelleting and steam":"Pelleting and steam","E. Cooling, screening and bulk loadout":"Cooling, screening and bulk loadout","F. Bagging and palletizing":"Bagging and robotic palletizing",
"G. Dust control":"Dust control","H. Controls and electrical":"Plant controls and MCC","I. Engineering and services":"Detailed engineering and MCE start-up services"}
rows="".join(f"<tr><td>{chr(65+i)}. {names[k]}</td><td class=n>{m(one[k])}</td><td class=n>{m(two[k])}</td></tr>" for i,k in enumerate(one))
def ownrows(o): return "".join(f"<tr><td>{d}</td><td class=n>{m(a)}</td><td class=n>{m(b)}</td></tr>" for d,a,b in o)
html=open('budget-summary/template.html').read()
for k,v in dict(ROWS=rows,T1=m(T1),T2=m(T2),L2=m(L2),PROV=m(PROV),P1=m(P1),
    OWN1=ownrows(own1),O1L=m(o1l),O1H=m(o1h),OWN2=ownrows(own2),O2L=m(o2l),O2H=m(o2h),
    I1L=mm(i1[0]),I1H=mm(i1[1]),I2L=mm(i2[0]),I2H=mm(i2[1]),IPL=mm(ip[0]),IPH=mm(ip[1]),
    T1M=mm(T1),T2M=mm(T2),P1M=mm(P1),L2M=mm(L2)).items():
    html=html.replace("{{"+k+"}}",v)
assert "{{" not in html
open('budget-summary/summary.html','w').write(html)
print(T1,T2,L2,P1,i1,i2,ip,o1l,o1h,o2l,o2h)
