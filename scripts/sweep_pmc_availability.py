"""Check every core candidate for a PMC record using the NCBI ID Converter.

Phase 3b only checked the 23 controlled non-fatty-acid targets. This sweeps all 70 so no
retrievable full text is missed because of an upstream filter.
"""
from __future__ import annotations

import json
import pathlib
import time
import urllib.parse
import urllib.request

CONV = "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/"
core = json.load(open("data/core_candidates.json"))
already = json.load(open("data/metadata/fulltext_sources.json"))
oa = json.load(open("data/metadata/oa_availability.json"))
pmids = [r["pmid"] for r in core]

out = {}
for i in range(0, len(pmids), 100):
    chunk = pmids[i:i+100]
    q = urllib.parse.urlencode({"ids": ",".join(chunk), "format": "json",
                                "tool": "npi", "email": "you@example.com"})
    with urllib.request.urlopen(f"{CONV}?{q}", timeout=60) as f:
        recs = json.loads(f.read().decode()).get("records", [])
    for r in recs:
        out[r.get("pmid")] = r.get("pmcid")
    time.sleep(0.5)

meta = {str(r["pmid"]): r for r in core}
out = {str(k): v for k, v in out.items() if k}
withpmc = {p: c for p, c in out.items() if c}
new = {p: c for p, c in withpmc.items()
       if p in meta and (p not in already or not already[p].get("pmcid"))}

print(f"core candidates            : {len(pmids)}")
print(f"with a PMC record          : {len(withpmc)}")
print(f"already fetched in Phase 3b: {sum(1 for p in already if already[p].get('pmcid'))}")
print(f"NEW, not yet retrieved     : {len(new)}\n")
rows = []
for p, c in sorted(new.items(), key=lambda kv: -int(meta[kv[0]]["year"] or 0)):
    m = meta[p]
    rows.append({"pmid": p, "pmcid": c, "year": m["year"], "title": m["title"],
                 "design": m["design"], "numeric": m["has_numeric_uv"],
                 "classes": m["nutrient_classes"],
                 "license": (oa.get(p) or {}).get("oa_status")})
    print(f"  {p:9s} {c:12s} {m['year']:4s} {'CTRL' if m['design']=='RCT/controlled' else '    '} "
          f"{'/'.join(m['nutrient_classes'])[:24]:24s} {m['title'][:52]}")
pathlib.Path("data/metadata/pmc_sweep.json").write_text(json.dumps(rows, indent=2))
print(f"\ncontrolled among the new: {sum(1 for r in rows if r['design']=='RCT/controlled')}")
