"""Rule-based title/abstract screening.

Produces a tiered triage so a human reviewer only reads plausible records.
Every decision stores the matched evidence terms so it is auditable.

The rules themselves live in src/screening/rules.py so that the living-review job can
screen newly published records against byte-identical logic. This script is the corpus
pass: read the register and the abstracts, screen every record, write the triage.
"""
from __future__ import annotations

import collections
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.screening.rules import pubmed_year, screen_abstract_record, sort_key

RAW = pathlib.Path("data/raw/pubmed")
abstracts = json.load(open(RAW / "abstracts.json"))
register = {r["pmid"]: r for r in json.load(open(RAW / "candidate_register.json"))}

rows = []
for pmid, rec in abstracts.items():
    decision = screen_abstract_record(rec)
    year = pubmed_year(rec["year"])
    rows.append({
        "pmid": pmid, "tier": decision.tier, "screen_reason": decision.reason,
        "title": rec["title"],
        # Normalised to the four-digit year. PubMed falls back to a free-text MedlineDate
        # ('2022 May-Jun 01') when a record has no PubDate/Year, and storing that verbatim
        # made this script's own sort key raise ValueError on re-run.
        "year": str(year) if year is not None else "",
        "journal": rec["journal"],
        "pubtypes": rec["pubtypes"],
        "doi": register.get(pmid, {}).get("doi"), "pmc": register.get(pmid, {}).get("pmc"),
        "found_by": register.get(pmid, {}).get("found_by", []),
        "evidence_terms": decision.evidence_terms,
        "abstract": rec["abstract"],
    })

rows.sort(key=sort_key)
json.dump(rows, open("data/interim_screening.json", "w"), indent=1)

counts = collections.Counter(r["tier"] for r in rows)
print("SCREENING RESULT")
for t, c in sorted(counts.items()):
    print(f"  {t:28s} {c:5d}")
print(f"  {'TOTAL':28s} {len(rows):5d}")
