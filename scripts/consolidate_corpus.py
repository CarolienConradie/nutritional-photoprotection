"""Merge gap-search PMIDs into the corpus, fetch missing abstracts, and quantify the
subset with an ORAL nutritional exposure AND a reported MED/erythemal-threshold outcome."""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from _ncbi import request_interval, tool_params

BASE="https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL=tool_params(); PAUSE=request_interval()
RAW=pathlib.Path("data/raw/pubmed"); TODAY=datetime.datetime.now(datetime.UTC).date().isoformat()

abstracts=json.load(open(RAW/"abstracts.json"))
gaps=json.load(open(RAW/"gap_searches.json"))
new=[d["pmid"] for g in gaps.values() for d in g["docs"] if d["pmid"] not in abstracts]
new=sorted(set(new)); print(f"new PMIDs from gap searches: {len(new)}")

def efetch(chunk):
    q=urllib.parse.urlencode({**TOOL,"db":"pubmed","id":",".join(chunk),"retmode":"xml","rettype":"abstract"})
    for a in range(4):
        try:
            with urllib.request.urlopen(f"{BASE}/efetch.fcgi?{q}",timeout=120) as r: return r.read().decode()
        except Exception:
            if a==3: raise
            time.sleep(3*(a+1))

for i in range(0,len(new),200):
    xml=efetch(new[i:i+200]); (RAW/f"abstracts.gap.{i:05d}.xml").write_text(xml)
    for art in ET.fromstring(xml).iter("PubmedArticle"):
        pmid=art.findtext(".//PMID")
        at=art.find(".//ArticleTitle")
        abstracts[pmid]={"pmid":pmid,
            "title":"".join(at.itertext()) if at is not None else "",
            "abstract":" ".join((("" if t.get("Label") in (None,"") else t.get("Label")+": ")+"".join(t.itertext())) for t in art.iter("AbstractText")).strip(),
            "mesh":[d.text for d in art.iter("DescriptorName")],
            "pubtypes":[p.text for p in art.iter("PublicationType")],
            "journal":art.findtext(".//Journal/Title") or "",
            "year":art.findtext(".//PubDate/Year") or art.findtext(".//PubDate/MedlineDate") or "",
            "doi":next((e.text for e in art.iter("ArticleId") if e.get("IdType")=="doi"),None),
            "pmc":next((e.text for e in art.iter("ArticleId") if e.get("IdType")=="pmc"),None),
            "retrieval_date":TODAY}
    time.sleep(PAUSE)
json.dump(abstracts,open(RAW/"abstracts.json","w"),indent=1)
print(f"corpus size: {len(abstracts)}")

MED  = re.compile(r"minimal erythema(l)? dose|minimum erythema(l)? dose|\bMED\b|erythemal? threshold|sunburn threshold|erythema(l)? sensitivity|UV sensitivity",re.I)
NUM  = re.compile(r"\d+(\.\d+)?\s*(mJ/cm|J/m|J/cm|SED\b)|increase[d]? (in )?MED|MED (rose|increased|rise)|%\s*(increase|change)",re.I)
ORAL = re.compile(r"\boral(ly)?\b|ingest|dietary|\bdiet\b|supplementat|consum|capsule|systemic|drink|beverage|\bfed\b",re.I)
TOP  = re.compile(r"\btopical(ly)?\b|\bcream\b|\bserum\b|emulsion|lotion|sunscreen|\bointment\b|applied to the skin",re.I)
HUM  = re.compile(r"volunteer|participant|subject|patient|healthy (men|women|adult)|randomi[sz]ed|placebo|double[- ]blind|human",re.I)
ANIM = re.compile(r"\bmice\b|\bmouse\b|\brats?\b|murine|hairless|\bpigs?\b|guinea pig",re.I)
NUT  = re.compile(r"omega[- ]?3|\bn-3\b|eicosapentaenoic|docosahexaenoic|\bEPA\b|\bDHA\b|fish oil|linoleic|arachidonic|"
                  r"polyunsaturated|\bPUFA\b|fatty acid|carotenoid|beta[- ]?carotene|lycopene|lutein|astaxanthin|"
                  r"vitamin [CDE]\b|tocopherol|ascorb|polyphenol|flavanol|catechin|green tea|cocoa|chocolate|"
                  r"nicotinamide|selenium|Polypodium|tomato|pomegranate|almond|nut |coenzyme Q|carnosic|"
                  r"anthocyan|proanthocyan|isoflavone|resveratrol|melon|citrus|xanthophyll|zeaxanthin|probiotic|collagen peptide",re.I)
REV  = re.compile(r"Review|Meta-Analysis|Editorial|Comment|Letter",re.I)

def matched(rx, text, limit=6):
    """The distinct strings a pattern actually matched, lowercased and capped.

    These are the terms that justify each screening decision. They were already being
    computed here and thrown away as booleans, while lit.screening_decisions took its
    evidence_terms from data/interim_screening.json -- written two steps earlier, before the
    gap searches were merged in. The result was that 695 of 2,128 decisions (32.7%) landed
    with evidence_terms = '{}', every one of them a gap-search arrival, while the loader's
    docstring promised "every screening decision carries the terms that triggered it".
    """
    seen = {}
    for m in rx.finditer(text):
        key = m.group(0).strip().lower()
        if key:
            seen.setdefault(key, None)
        if len(seen) >= limit:
            break
    return list(seen)


rows=[]
for pmid,r in abstracts.items():
    t=f"{r['title']} {r['abstract']}"; pt=" ".join(r["pubtypes"])
    is_review = bool(REV.search(pt)) and not re.search(r"Clinical Trial|Randomized",pt,re.I)
    animal_only = bool(ANIM.search(t)) and not HUM.search(t)
    oral,top = bool(ORAL.search(t)), bool(TOP.search(t))
    evidence = {k:v for k,v in {
        "med": matched(MED,t), "numeric_uv": matched(NUM,t), "nutrient": matched(NUT,t),
        "oral": matched(ORAL,t), "topical": matched(TOP,t),
        "human": matched(HUM,t), "animal": matched(ANIM,t),
        "review_pubtype": matched(REV,pt),
    }.items() if v}
    rows.append({"pmid":pmid,"year":r["year"],"title":r["title"],"journal":r["journal"],
        "doi":r.get("doi"),"pmc":r.get("pmc"),"pubtypes":r["pubtypes"],
        "has_med_outcome":bool(MED.search(t)),"has_numeric_uv":bool(NUM.search(t)),
        "oral":oral,"topical":top,"route":"oral" if oral and not top else "topical" if top and not oral else "both" if oral and top else "unclear",
        "human":bool(HUM.search(t)) or "Humans" in r["mesh"],"animal_only":animal_only,
        "is_review":is_review,"nutritional":bool(NUT.search(t)),
        "evidence_terms":evidence,"abstract":r["abstract"]})

def extractable(r):
    return (r["has_med_outcome"] and r["nutritional"] and r["human"] and not r["animal_only"]
            and not r["is_review"] and r["route"] in ("oral","both"))
core=[r for r in rows if extractable(r)]
json.dump(rows,open("data/corpus_screened.json","w"),indent=1)
json.dump(core,open("data/core_candidates.json","w"),indent=1)

print(f"\nCORE EXTRACTION CANDIDATES (human + oral/dietary + MED-type outcome, primary studies): {len(core)}")
print(f"  ...of which abstract shows numeric UV dose/change: {sum(1 for r in core if r['has_numeric_uv'])}")
FA=re.compile(r"omega[- ]?3|\bn-3\b|eicosapentaenoic|docosahexaenoic|\bEPA\b|\bDHA\b|fish oil|linoleic|\bPUFA\b|polyunsaturated|fatty acid",re.I)
fa=[r for r in core if FA.search(f"{r['title']} {r['abstract']}")]
print(f"  ...of which involve fatty acids: {len(fa)}")
for r in sorted(fa,key=lambda x:-int(x['year'] or 0)):
    print(f"      {r['pmid']:9s} {r['year']:4s} {r['title'][:96]}")
