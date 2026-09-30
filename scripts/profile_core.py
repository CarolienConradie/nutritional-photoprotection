"""Profile the core extraction candidates: nutrient class, design, sample size, open access."""
from __future__ import annotations

import collections
import csv
import json
import re

core=json.load(open("data/core_candidates.json"))
CLASSES=[("omega3",r"omega[- ]?3|\bn-3\b|eicosapentaenoic|docosahexaenoic|\bEPA\b|\bDHA\b|fish oil|alpha[- ]linolenic"),
 ("omega6_pufa",r"omega[- ]?6|\bn-6\b|linoleic|arachidonic|gamma-linolenic|\bGLA\b"),
 ("carotenoid",r"carotenoid|beta[- ]?carotene|β-carotene|lycopene|lutein|zeaxanthin|astaxanthin|xanthophyll|tomato|paprika"),
 ("vitamin_CE",r"vitamin [CE]\b|tocopherol|ascorb"),
 ("polyphenol",r"polyphenol|flavanol|catechin|green tea|cocoa|chocolate|EGCG|anthocyan|proanthocyan|resveratrol|isoflavone|pomegranate|red orange|citrus|rosemary|procyanidin"),
 ("botanical_extract",r"Polypodium|melon|almond|avocado|curcum|sage|areca|Helichrysum|extract"),
 ("vitamin_D",r"vitamin D\b|cholecalciferol"),
 ("other_micronutrient",r"nicotinamide|selenium|zinc|coenzyme Q|collagen peptide|cysteine peptide|glutathione|probiotic")]
SIZE=re.compile(r"\b(\d{1,4})\s*(?:healthy\s+)?(?:volunteers|participants|subjects|patients|women|men|individuals|adults)\b",re.I)
NEQ=re.compile(r"\bn\s*=\s*(\d{1,4})",re.I)
RCT=re.compile(r"randomi[sz]ed|double[- ]blind|placebo[- ]controlled|crossover|cross[- ]over",re.I)

rows=[]
for r in core:
    t=f"{r['title']} {r['abstract']}"
    cls=[c for c,p in CLASSES if re.search(p,t,re.I)]
    sizes=[int(x) for x in NEQ.findall(t)]+[int(x) for x in SIZE.findall(t)]
    sizes=[s for s in sizes if 3<=s<=5000]
    rows.append({**r,"nutrient_classes":cls,
        "n_reported":max(sizes) if sizes else None,
        "design":"RCT/controlled" if RCT.search(t) or any("Randomized" in p for p in r["pubtypes"]) else "uncontrolled/other",
        "open_access":bool(r.get("pmc"))})
json.dump(rows,open("data/core_candidates.json","w"),indent=1)

with open("reports/generated/source_inventory_core.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["pmid","year","design","n_reported","nutrient_classes","route","open_access","pmc","doi","journal","title","pubmed_url"])
    for r in sorted(rows,key=lambda x:-int(x["year"] or 0)):
        w.writerow([r["pmid"],r["year"],r["design"],r["n_reported"] or "","|".join(r["nutrient_classes"]),
                    r["route"],r["open_access"],r.get("pmc") or "",r.get("doi") or "",r["journal"],r["title"],
                    f"https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/"])

print(f"CORE CANDIDATES: {len(rows)}")
print(f"  controlled/randomized: {sum(1 for r in rows if r['design']=='RCT/controlled')}")
print(f"  open access (PMC):     {sum(1 for r in rows if r['open_access'])}")
ns=[r['n_reported'] for r in rows if r['n_reported']]
print(f"  sample size stated in abstract: {len(ns)}/{len(rows)}  median {sorted(ns)[len(ns)//2]}  sum {sum(ns)}")
print("\nBY NUTRIENT CLASS (studies may appear in >1):")
c=collections.Counter(x for r in rows for x in r["nutrient_classes"])
for k,v in c.most_common(): print(f"  {k:22s} {v:3d}")
print(f"  {'(unclassified)':22s} {sum(1 for r in rows if not r['nutrient_classes']):3d}")
print("\nBY DECADE:")
d=collections.Counter((int(r['year'])//10*10) for r in rows if r['year'].isdigit())
for k,v in sorted(d.items()): print(f"  {k}s {v}")
