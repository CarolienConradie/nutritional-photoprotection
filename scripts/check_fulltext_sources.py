"""Identify which Phase 3b targets have text-minable full text in the Europe PMC OA subset.

Europe PMC's Open Access subset is explicitly licensed for text mining. Bronze OA (free to
read on a publisher site, no reuse licence) is NOT, so those are flagged for manual reading
rather than automated retrieval.
"""
from __future__ import annotations

import collections
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
OUT = pathlib.Path("data/metadata/fulltext_sources.json")

core = json.load(open("data/core_candidates.json"))
oa = json.load(open("data/metadata/oa_availability.json"))
FA = re.compile(r"omega[- ]?3|eicosapentaenoic|docosahexaenoic|\bEPA\b|\bDHA\b|fish oil|linoleic|\bPUFA\b", re.I)

targets = []
for r in core:
    if FA.search(f"{r['title']} {r['abstract']}"):
        continue                                  # fatty-acid set already extracted
    if r["design"] != "RCT/controlled":
        continue
    o = oa.get(r["pmid"], {})
    if not (o.get("is_oa") or r["has_numeric_uv"]):
        continue
    targets.append({**r, "oa": o})

def epmc(pmid):
    q = urllib.parse.urlencode({"query": f"EXT_ID:{pmid} AND SRC:MED", "format": "json",
                                "resultType": "core", "pageSize": 1})
    try:
        with urllib.request.urlopen(f"{EPMC}/search?{q}", timeout=40) as f:
            res = json.loads(f.read().decode())["resultList"]["result"]
            return res[0] if res else {}
    # Network (OSError), malformed JSON (ValueError), or a payload missing resultList.
    except (OSError, ValueError, KeyError) as e:
        return {"_error": str(e)}

out = {}
for t in targets:
    d = epmc(t["pmid"])
    ft = d.get("fullTextIdList", {}).get("fullTextId", []) if isinstance(d, dict) else []
    out[t["pmid"]] = {
        "title": t["title"][:100], "year": t["year"],
        "nutrient_classes": t["nutrient_classes"],
        "numeric_in_abstract": t["has_numeric_uv"],
        "unpaywall_status": t["oa"].get("oa_status"),
        "unpaywall_url": t["oa"].get("url"),
        "pmcid": d.get("pmcid"),
        "epmc_open_access": d.get("isOpenAccess") == "Y",
        "in_epmc_oa_subset": d.get("inEPMCOA") == "Y",
        "has_full_text_xml": bool(ft),
        "license": d.get("license"),
    }
    time.sleep(0.25)

OUT.write_text(json.dumps(out, indent=2))

minable = [p for p, v in out.items() if v["in_epmc_oa_subset"] and v["has_full_text_xml"]]
readable = [p for p, v in out.items() if p not in minable and v["unpaywall_url"]]
abstract_only = [p for p, v in out.items() if p not in minable and not v["unpaywall_url"]]

print(f"Phase 3b targets: {len(out)} controlled non-fatty-acid trials\n")
print(f"  Europe PMC OA subset, full text XML retrievable : {len(minable)}")
print(f"  free to read but not licensed for mining        : {len(readable)}")
print(f"  abstract only (numeric values in abstract)      : {len(abstract_only)}")
print(f"\nlicences in the minable set: "
      f"{dict(collections.Counter(out[p]['license'] for p in minable))}")
print("\n=== TEXT-MINABLE (automated extraction) ===")
for p in sorted(minable, key=lambda x: -int(out[x]['year'] or 0)):
    v = out[p]
    print(f"  {p:9s} {v['year']:4s} {v['pmcid'] or '':12s} {v['license'] or '?':10s} {v['title'][:56]}")
print("\n=== FREE TO READ, MANUAL (not licensed for bulk mining) ===")
for p in sorted(readable, key=lambda x: -int(out[x]['year'] or 0)):
    v = out[p]
    print(f"  {p:9s} {v['year']:4s} {v['unpaywall_status']:8s} {v['title'][:62]}")
