"""Separate oral/dietary exposure from topical application, and index by nutrient class."""
from __future__ import annotations

import collections
import json
import re

rows = json.load(open("data/interim_screening.json"))
ORAL = re.compile(r"\boral(ly)?\b|ingest|dietary|\bdiet\b|supplementat|consum|capsule|\bfed\b|feeding|"
                  r"nutritional intervention|food supplement|drink|beverage|per os|systemic (administration|ascorbic)", re.I)
TOPICAL = re.compile(r"\btopical(ly)?\b|\bcream\b|\bserum\b|\bemulsion\b|\blotion\b|applied to the skin|"
                     r"\bgel\b|sunscreen|\bointment\b|cutaneous application", re.I)
O3 = re.compile(r"omega[- ]?3|\bn-3\b|eicosapentaenoic|docosahexaenoic|\bEPA\b|\bDHA\b|fish oil|alpha[- ]linolenic", re.I)
O6 = re.compile(r"omega[- ]?6|\bn-6\b|linoleic|arachidonic|\bPUFA\b|polyunsaturated|safflower|sunflower oil|seed oil", re.I)

for r in rows:
    t = f"{r['title']} {r['abstract']}"
    oral, top = bool(ORAL.search(t)), bool(TOPICAL.search(t))
    r["route"] = "oral" if oral and not top else "topical" if top and not oral else "both" if oral and top else "unclear"
    r["nutrient_class"] = ([] + (["omega3"] if O3.search(t) else []) + (["omega6"] if O6.search(t) else [])
                           + (["antioxidant"] if "antiox" in r["evidence_terms"] else []))
json.dump(rows, open("data/interim_screening.json", "w"), indent=1)

print("ROUTE x TIER (T1/T2 only)")
c = collections.Counter((r["tier"], r["route"]) for r in rows if r["tier"].startswith(("T1", "T2")))
for k, v in sorted(c.items()): print(f"  {k[0]:24s} {k[1]:8s} {v}")

print("\n=== ORAL/BOTH + T1(MED) ===")
for r in rows:
    if r["tier"] == "T1_primary_MED" and r["route"] in ("oral", "both"):
        print(f"{r['pmid']:9s} {r['year']:4s} {'/'.join(r['nutrient_class']) or '-':22s} {r['title'][:96]}")

print("\n=== ALL FATTY-ACID (omega3/omega6) RECORDS, any tier, oral/unclear ===")
for r in rows:
    if set(r["nutrient_class"]) & {"omega3", "omega6"} and r["route"] in ("oral", "both", "unclear") \
       and r["tier"].startswith(("T1", "T2", "T4")):
        print(f"{r['pmid']:9s} {r['year']:4s} {r['tier'][:6]:6s} {r['route'][:7]:7s} {'/'.join(r['nutrient_class']):18s} {r['title'][:88]}")
