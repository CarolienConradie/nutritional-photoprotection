"""Targeted recall checks: linoleic acid / dietary fat human UV trials, and key author groups."""
from __future__ import annotations

import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

from _ncbi import request_interval, tool_params

BASE="https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL=tool_params(); PAUSE=request_interval()
RAW=pathlib.Path("data/raw/pubmed"); TODAY=datetime.datetime.now(datetime.UTC).date().isoformat()

GAPS={
 "g01_linoleic_human_uv":'(linoleic[tiab] OR "omega-6"[tiab] OR "n-6"[tiab] OR "seed oil*"[tiab] OR "safflower"[tiab] OR "sunflower oil"[tiab] OR "corn oil"[tiab] OR "soybean oil"[tiab]) AND (erythema[tiab] OR sunburn[tiab] OR "minimal erythema"[tiab]) AND humans[mh]',
 "g02_dietary_fat_uv_human":'(("dietary fat"[tiab] OR "fat intake"[tiab] OR "low-fat diet"[tiab] OR "saturated fat"[tiab] OR "polyunsaturated fat"[tiab]) AND (skin[tiab] AND (ultraviolet[tiab] OR UV[tiab] OR sun[tiab]))) AND humans[mh]',
 "g03_rhodes_group":'Rhodes LE[au] AND (erythema[tiab] OR ultraviolet[tiab] OR photoprotect*[tiab] OR "fatty acid*"[tiab])',
 "g04_pilkington":'Pilkington SM[au] OR (Kendall AC[au] AND skin[tiab])',
 "g05_med_trial_any":'"minimal erythema dose"[tiab] AND (randomized controlled trial[pt] OR clinical trial[pt] OR "double-blind"[tiab] OR placebo[tiab])',
 "g06_omega3_sunburn_sysrev":'((omega-3[tiab] OR "fish oil"[tiab] OR EPA[tiab]) AND (erythema[tiab] OR sunburn[tiab] OR photoprotect*[tiab])) AND (systematic[sb] OR meta-analysis[pt])',
 "g07_black_dietaryfat":'Black HS[au] AND (fat[tiab] OR "fatty acid*"[tiab] OR skin[tiab])',
 "g08_nutrient_med_broad":'("erythema* threshold*"[tiab] OR "sunburn threshold"[tiab] OR "UV sensitivity"[tiab] OR "photosensitivity"[tiab]) AND (supplement*[tiab] OR dietary[tiab] OR oral[tiab]) AND humans[mh]',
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
PAGE=500; MAX_IDS=5000

def esearch_all(term):
    """Every matching PMID, paging with retstart. g08_nutrient_med_broad matched 506 and
    kept 300 under the old retmax=300 cap -- 41% of the hits discarded by a query whose
    only job was to check that the main search had not missed anything."""
    ids=[]; first=None
    while True:
        res=json.loads(eutil("esearch",{"db":"pubmed","term":term,"retmax":PAGE,
                                        "retstart":len(ids),"retmode":"json"}))
        r=res.get("esearchresult",{})
        if "idlist" not in r:
            raise RuntimeError(f"ESearch returned no idlist for {term!r}: {r.get('ERROR', r)}")
        first=first or res
        ids.extend(r["idlist"]); total=int(r["count"])
        if len(ids)>=total or not r["idlist"] or len(ids)>=MAX_IDS:
            if len(ids)<total:
                print(f"  WARNING: stopped at {len(ids)} of {total} hits (MAX_IDS)",file=sys.stderr)
            return ids,total,first
        time.sleep(PAUSE)

out={}
for k,term in GAPS.items():
    ids,n,res=esearch_all(term)
    (RAW/f"{k}.esearch.json").write_text(json.dumps(
        {"query":term,"retrieved":TODAY,"retrieved_ids":len(ids),"total_hits":n,
         "idlist":ids,"result":res},indent=2))
    time.sleep(PAUSE)
    docs=[]
    for i in range(0,len(ids),200):
        s=json.loads(eutil("esummary",{"db":"pubmed","id":",".join(ids[i:i+200]),"retmode":"json"}))
        for p in ids[i:i+200]:
            d=s.get("result",{}).get(p)
            if d: docs.append({"pmid":p,"year":(d.get("pubdate") or "")[:4],"title":d.get("title",""),
                               "pubtypes":d.get("pubtype",[]),
                               "doi":next((a["value"] for a in d.get("articleids",[]) if a["idtype"]=="doi"),None)})
        time.sleep(PAUSE)
    out[k]={"term":term,"count":n,"docs":docs}
    print(f"\n### {k}  (total hits {n})")
    for d in sorted(docs,key=lambda x:-int(x["year"] or 0))[:40]:
        ct = "TRIAL" if any("Trial" in p for p in d["pubtypes"]) else "     "
        print(f"  {d['pmid']:9s} {d['year']:4s} {ct} {d['title'][:100]}")
json.dump(out,open(RAW/"gap_searches.json","w"),indent=1)
