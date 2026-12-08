"""Check Unpaywall for legal open-access full text for every core candidate.

Phase 1 recorded PMC status only. Unpaywall also covers publisher OA, author manuscripts and
repository deposits, so the true accessible fraction may be higher than 2/70.
"""
from __future__ import annotations

import collections
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from _ncbi import CONTACT_EMAIL

EMAIL = CONTACT_EMAIL
if not EMAIL:
    # Unpaywall refuses requests without one, so stop before making any.
    sys.exit("Set NCBI_EMAIL: Unpaywall needs a contact email on every request.")
OUT = pathlib.Path("data/metadata/oa_availability.json")

def unpaywall(doi):
    url = f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={EMAIL}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": f"HTTP {e.code}"}
    # URLError subclasses OSError; a malformed body raises JSONDecodeError, a ValueError.
    except (OSError, ValueError) as e:
        return {"_error": str(e)}

core = json.load(open("data/core_candidates.json"))
fa = json.load(open("data/metadata/fatty_acid_evidence_curated.json"))
targets = {r["pmid"]: r.get("doi") for r in core}
for r in fa:
    # prefer any non-null DOI: setdefault would keep an existing None
    if r.get("doi"):
        targets[r["pmid"]] = r["doi"]

# Backfill DOIs from the raw EFetch XML. The first 1,423 abstracts were fetched before DOI
# parsing was added, so abstracts.json carries no DOI for them.
missing = {p for p, d in targets.items() if not d}
if missing:
    for x in sorted(pathlib.Path("data/raw/pubmed").glob("abstracts*.xml")):
        for art in ET.fromstring(x.read_text()).iter("PubmedArticle"):
            pmid = art.findtext(".//PMID")
            if pmid in missing:
                doi = next((e.text for e in art.iter("ArticleId")
                            if e.get("IdType") == "doi"), None)
                if doi:
                    targets[pmid] = doi
    print(f"backfilled DOIs from XML; still missing: "
          f"{sum(1 for d in targets.values() if not d)}/{len(targets)}")

results = {}
for i, (pmid, doi) in enumerate(sorted(targets.items()), 1):
    if not doi:
        results[pmid] = {"doi": None, "status": "no_doi"}
        continue
    d = unpaywall(doi)
    if "_error" in d:
        results[pmid] = {"doi": doi, "status": "lookup_failed", "detail": d["_error"]}
    else:
        loc = d.get("best_oa_location") or {}
        results[pmid] = {"doi": doi, "is_oa": d.get("is_oa", False),
                         "oa_status": d.get("oa_status"),
                         "host_type": loc.get("host_type"),
                         "url": loc.get("url_for_pdf") or loc.get("url"),
                         "version": loc.get("version"),
                         "title": (d.get("title") or "")[:90]}
    if i % 20 == 0:
        print(f"  {i}/{len(targets)}", file=sys.stderr)
    time.sleep(0.12)

OUT.write_text(json.dumps(results, indent=2))
oa = [p for p, r in results.items() if r.get("is_oa")]
print(f"\ncore+curated records checked: {len(results)}")
print(f"legally open access via Unpaywall: {len(oa)}  ({100*len(oa)/len(results):.0f}%)")
print("\nby oa_status:", dict(collections.Counter(r.get("oa_status") for r in results.values())))
print("by host_type:", dict(collections.Counter(r.get("host_type") for r in results.values() if r.get("is_oa"))))

KEY = {"12771037":"rhodes_2003 comparator MED","1417068":"orengo_1992 point estimate",
       "31518521":"kendall_2019 null magnitude","8040603":"rhodes_1994 per-timepoint n",
       "7561154":"rhodes_1995 per-timepoint n","23364005":"pilkington_2013",
       "28884844":"bend_2018","9536243":"rhodes_1998","24311515":"pilkington companion",
       "27572109":"pilkington companion"}
print("\n=== the blocking omega-3 papers ===")
for pmid, why in KEY.items():
    r = results.get(pmid, {"status":"not checked"})
    mark = "OPEN" if r.get("is_oa") else "----"
    print(f"  {mark}  {pmid:9s} {why:32s} {r.get('oa_status') or r.get('status')}")
    if r.get("is_oa"): print(f"        {r.get('url')}")
