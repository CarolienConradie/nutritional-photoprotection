"""Discover and inspect GEO series relevant to human skin UV response."""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

from _ncbi import request_interval, tool_params

BASE="https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL=tool_params(); PAUSE=request_interval()
RAW=pathlib.Path("data/raw/geo"); RAW.mkdir(parents=True,exist_ok=True)
TODAY=datetime.datetime.now(datetime.UTC).date().isoformat()

QUERIES={
 "geo01_uv_skin_human":'(ultraviolet[All Fields] OR "UVB"[All Fields] OR "UVA"[All Fields] OR "solar simulated"[All Fields]) AND skin[All Fields] AND "Homo sapiens"[Organism] AND ("expression profiling by array"[DataSet Type] OR "expression profiling by high throughput sequencing"[DataSet Type])',
 "geo02_uv_keratinocyte":'(ultraviolet[All Fields] OR UVB[All Fields] OR UVA[All Fields]) AND (keratinocyte*[All Fields] OR epidermis[All Fields] OR fibroblast*[All Fields]) AND "Homo sapiens"[Organism]',
 "geo03_uv_invivo_erythema":'(ultraviolet[All Fields] OR UVR[All Fields]) AND (erythema[All Fields] OR sunburn[All Fields] OR "in vivo"[All Fields]) AND skin[All Fields] AND "Homo sapiens"[Organism]',
 "geo04_fattyacid_skin":'("fatty acid*"[All Fields] OR "omega-3"[All Fields] OR EPA[All Fields] OR DHA[All Fields] OR "polyunsaturated"[All Fields] OR "linoleic"[All Fields]) AND (skin[All Fields] OR keratinocyte*[All Fields]) AND "Homo sapiens"[Organism]',
 "geo05_uv_nutrition":'(ultraviolet[All Fields] OR UVB[All Fields]) AND (diet*[All Fields] OR supplement*[All Fields] OR antioxidant*[All Fields] OR carotenoid*[All Fields]) AND skin[All Fields]',
}
def eutil(ep,params):
    q=urllib.parse.urlencode({**TOOL,**params})
    for a in range(4):
        try:
            with urllib.request.urlopen(f"{BASE}/{ep}.fcgi?{q}",timeout=90) as r: return r.read().decode()
        except Exception as e:            # transient NCBI throttling / network
            if a==3: raise
            print(f"  retry {a+1} ({e})", file=sys.stderr)
            time.sleep(3*(a+1))

series={}
for k,term in QUERIES.items():
    res=json.loads(eutil("esearch",{"db":"gds","term":term,"retmax":200,"retmode":"json"}))
    ids=res["esearchresult"]["idlist"]; n=int(res["esearchresult"]["count"])
    (RAW/f"{k}.esearch.json").write_text(json.dumps({"query":term,"retrieved":TODAY,"result":res},indent=2))
    print(f"{k}: {n} hits, {len(ids)} retrieved")
    time.sleep(PAUSE)
    for i in range(0,len(ids),100):
        s=json.loads(eutil("esummary",{"db":"gds","id":",".join(ids[i:i+100]),"retmode":"json"}))
        (RAW/f"{k}.esummary.{i}.json").write_text(json.dumps(s,indent=2))
        for uid,d in s.get("result",{}).items():
            if uid=="uids" or not isinstance(d,dict): continue
            acc=d.get("accession","")
            if not acc.startswith("GSE"): continue
            rec=series.setdefault(acc,{
                "accession":acc,"title":d.get("title",""),"summary":d.get("summary","")[:900],
                "taxon":d.get("taxon",""),"n_samples":d.get("n_samples"),"gdstype":d.get("gdstype",""),
                "pubdate":d.get("PDAT",""),"pmids":d.get("PubMedIds",[]),
                "url":f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={acc}",
                "found_by":[],"retrieval_date":TODAY})
            rec["found_by"].append(k)
        time.sleep(PAUSE)

UVRX=re.compile(r"\bUV[ABC]?\b|ultraviolet|solar[- ]simulat|sunburn|photoag|erythema",re.I)
HUMAN=lambda r: "Homo sapiens" in (r["taxon"] or "")
scored=[]
for r in series.values():
    t=f"{r['title']} {r['summary']}"
    r["uv_relevant"]=bool(UVRX.search(t)); r["human"]=HUMAN(r)
    r["in_vivo_skin"]=bool(re.search(r"in vivo|volunteer|biopsy|buttock|human skin|subject",t,re.I))
    scored.append(r)
json.dump(scored,open(RAW/"geo_series_register.json","w"),indent=1)

prio=[r for r in scored if r["uv_relevant"] and r["human"]]
prio.sort(key=lambda r:(not r["in_vivo_skin"], -(r["n_samples"] or 0)))
print(f"\nTotal GSE found: {len(scored)} | human+UV relevant: {len(prio)}\n")
print("=== HUMAN + UV-RELEVANT GEO SERIES (in-vivo first) ===")
for r in prio[:45]:
    print(f"{r['accession']:10s} n={r['n_samples']!s:>4s} {'INVIVO' if r['in_vivo_skin'] else '      '} {r['pubdate'][:10]:10s} {r['title'][:92]}")
