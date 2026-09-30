"""Rule-based title/abstract screening.

Produces a tiered triage so a human reviewer only reads plausible records.
Every decision stores the matched evidence terms so it is auditable.
"""
from __future__ import annotations

import collections
import json
import pathlib
import re

RAW = pathlib.Path("data/raw/pubmed")
abstracts = json.load(open(RAW / "abstracts.json"))
register = {r["pmid"]: r for r in json.load(open(RAW / "candidate_register.json"))}

def rx(*words): return re.compile("|".join(words), re.I)

MED_RX   = rx(r"minimal erythema(l)? dose", r"\bMED\b", r"minimum erythema")
ERY_RX   = rx(r"erythema", r"sunburn", r"skin reddening")
UV_RX    = rx(r"ultraviolet", r"\bUV[ABC]?\b", r"solar[- ]simulated", r"solar simulator", r"photoprotect", r"sun exposure")
FA_RX    = rx(r"omega[- ]?3", r"omega[- ]?6", r"\bn-3\b", r"\bn-6\b", r"eicosapentaenoic", r"docosahexaenoic",
              r"\bEPA\b", r"\bDHA\b", r"fish oil", r"linoleic", r"arachidonic", r"polyunsaturated", r"\bPUFA\b",
              r"fatty acid", r"alpha[- ]linolenic")
AOX_RX   = rx(r"antioxidant", r"carotenoid", r"beta[- ]?carotene", r"β-carotene", r"lycopene", r"lutein",
              r"astaxanthin", r"vitamin [CE]\b", r"tocopherol", r"ascorb", r"polyphenol", r"flavanol",
              r"green tea", r"catechin", r"nicotinamide", r"selenium", r"Polypodium")
DIET_RX  = rx(r"supplement", r"dietary", r"\bdiet\b", r"oral intake", r"nutrition", r"ingest", r"consumption",
              r"food", r"capsule", r"\borally\b")
HUMAN_RX = rx(r"volunteer", r"participant", r"subject", r"patient", r"healthy (men|women|adult|volunteer)",
              r"\bhuman\b", r"randomi[sz]ed", r"double[- ]blind", r"placebo", r"crossover", r"cross[- ]over")
ANIMAL_RX= rx(r"\bmice\b", r"\bmouse\b", r"\brats?\b", r"murine", r"hairless mice", r"\bpigs?\b", r"\bswine\b",
              r"guinea pig", r"zebrafish", r"\bC57BL")
CELL_RX  = rx(r"keratinocyte", r"fibroblast", r"cell line", r"HaCaT", r"in vitro", r"\bHEK\b", r"3D skin model",
              r"reconstructed (human )?epidermis")
REVIEW_RX= rx(r"^review$", r"systematic review", r"meta-analysis", r"narrative review", r"\beditorial\b",
              r"\bcomment\b", r"letter")

rows = []
for pmid, rec in abstracts.items():
    text = f"{rec['title']} {rec['abstract']}"
    mesh = " ".join(m or "" for m in rec["mesh"])
    ptypes = " ".join(rec["pubtypes"])

    def hits(r, s=text): return sorted({m.group(0).lower() for m in r.finditer(s)})

    h = {
        "med": hits(MED_RX), "erythema": hits(ERY_RX), "uv": hits(UV_RX),
        "fatty_acid": hits(FA_RX), "antiox": hits(AOX_RX), "diet": hits(DIET_RX),
        "human": hits(HUMAN_RX), "animal": hits(ANIMAL_RX), "cell": hits(CELL_RX),
    }
    is_human = bool(h["human"]) or "Humans" in rec["mesh"]
    is_review = bool(REVIEW_RX.search(ptypes)) and not re.search(r"Clinical Trial|Randomized", ptypes, re.I)
    has_nutrition = bool(h["fatty_acid"] or h["antiox"]) and bool(h["diet"] or h["fatty_acid"] or h["antiox"])
    has_uv_outcome = bool(h["med"] or h["erythema"]) and bool(h["uv"])

    # tiering
    if is_review and (has_nutrition and (h["uv"] or h["erythema"])):
        tier, reason = "T3_review_source_mining", "review/meta-analysis usable for reference chasing"
    elif is_review:
        tier, reason = "X_review_offtopic", "review without nutrition+UV combination"
    elif not is_human and (h["animal"] or h["cell"]):
        tier, reason = "X_nonhuman", "animal or cell-only evidence"
    elif has_uv_outcome and has_nutrition and is_human and h["med"]:
        tier, reason = "T1_primary_MED", "human + nutritional exposure + MED reported"
    elif has_uv_outcome and has_nutrition and is_human:
        tier, reason = "T2_human_uv_nutrition", "human + nutritional exposure + UV erythema outcome (MED unclear)"
    elif has_nutrition and h["uv"] and is_human:
        tier, reason = "T4_human_uv_mechanistic", "human + nutrition + UV but non-erythema outcome"
    else:
        tier, reason = "X_irrelevant", "does not meet exposure+outcome combination"

    rows.append({
        "pmid": pmid, "tier": tier, "screen_reason": reason,
        "title": rec["title"], "year": rec["year"], "journal": rec["journal"],
        "pubtypes": rec["pubtypes"],
        "doi": register.get(pmid, {}).get("doi"), "pmc": register.get(pmid, {}).get("pmc"),
        "found_by": register.get(pmid, {}).get("found_by", []),
        "evidence_terms": {k: v for k, v in h.items() if v},
        "abstract": rec["abstract"],
    })

rows.sort(key=lambda r: (r["tier"], -int(r["year"] or 0)))
json.dump(rows, open("data/interim_screening.json", "w"), indent=1)

counts = collections.Counter(r["tier"] for r in rows)
print("SCREENING RESULT")
for t, c in sorted(counts.items()):
    print(f"  {t:28s} {c:5d}")
print(f"  {'TOTAL':28s} {len(rows):5d}")
