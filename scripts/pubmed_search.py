"""Phase 1: systematic PubMed discovery for nutrition x UV-erythema evidence.

Runs a pre-registered set of queries against NCBI E-utilities, stores the raw
ESearch/ESummary payloads under data/raw/pubmed/, and emits a deduplicated
candidate register.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
RAW = pathlib.Path("data/raw/pubmed")
RAW.mkdir(parents=True, exist_ok=True)
TODAY = datetime.datetime.now(datetime.UTC).date().isoformat()
TOOL = {"tool": "nutritional-photoprotection", "email": "you@example.com"}

QUERIES = {
 "q01_med_omega3": '"minimal erythema dose"[tiab] AND (omega-3[tiab] OR n-3[tiab] OR EPA[tiab] OR DHA[tiab] OR "fish oil"[tiab] OR eicosapentaenoic[tiab] OR docosahexaenoic[tiab])',
 "q02_med_linoleic": '"minimal erythema dose"[tiab] AND (linoleic[tiab] OR omega-6[tiab] OR n-6[tiab] OR PUFA[tiab] OR "polyunsaturated"[tiab] OR arachidonic[tiab])',
 "q03_med_antioxidant": '"minimal erythema dose"[tiab] AND (antioxidant*[tiab] OR carotenoid*[tiab] OR "beta-carotene"[tiab] OR lycopene[tiab] OR "vitamin E"[tiab] OR "vitamin C"[tiab] OR tocopherol[tiab] OR polyphenol*[tiab] OR flavanol*[tiab])',
 "q04_med_any_supp": '"minimal erythema dose"[tiab] AND (supplement*[tiab] OR diet*[tiab] OR nutrition*[tiab] OR oral[tiab]) AND humans[mh]',
 "q05_uv_erythema_diet": '(erythema[tiab] AND (ultraviolet[tiab] OR UV[tiab] OR "solar simulated"[tiab])) AND (diet*[tiab] OR nutrition*[tiab] OR supplement*[tiab]) AND humans[mh]',
 "q06_fattyacid_skin_uv": '(("fatty acid"[tiab] OR "fatty acids"[tiab]) AND skin[tiab] AND (ultraviolet[tiab] OR UV[tiab])) AND humans[mh]',
 "q07_photoprotection_nutrition": '("systemic photoprotection"[tiab] OR "oral photoprotection"[tiab] OR "nutritional photoprotection"[tiab] OR "dietary photoprotection"[tiab])',
 "q08_epa_sunburn": '(eicosapentaenoic[tiab] OR "fish oil"[tiab] OR omega-3[tiab]) AND (sunburn[tiab] OR "UV-induced"[tiab] OR photosensitivit*[tiab] OR "solar simulated radiation"[tiab]) AND humans[mh]',
 "q09_carotenoid_uv_human": '(carotenoid*[tiab] OR "beta-carotene"[tiab] OR lycopene[tiab] OR lutein[tiab] OR astaxanthin[tiab]) AND (erythema[tiab] OR "UV protection"[tiab] OR photoprotect*[tiab]) AND humans[mh]',
 "q10_uv_p53_diet": '(ultraviolet[tiab] OR UV[tiab]) AND skin[tiab] AND (p53[tiab] OR "DNA damage"[tiab] OR "thymine dimer"[tiab] OR "cyclobutane pyrimidine"[tiab]) AND (omega-3[tiab] OR "fish oil"[tiab] OR EPA[tiab] OR supplement*[tiab] OR antioxidant*[tiab]) AND humans[mh]',
 "q11_reviews": '(("minimal erythema dose"[tiab] OR photoprotect*[tiab]) AND (diet*[tiab] OR nutrition*[tiab] OR supplement*[tiab] OR "fatty acid*"[tiab] OR antioxidant*[tiab])) AND (systematic[sb] OR meta-analysis[pt] OR review[pt])',
 "q12_uv_prostaglandin_skin": '(ultraviolet[tiab] OR UV[tiab]) AND skin[tiab] AND (prostaglandin*[tiab] OR "PGE2"[tiab] OR "lipid mediator*"[tiab] OR eicosanoid*[tiab]) AND humans[mh]',
}

def eutil(endpoint: str, params: dict) -> str:
    q = urllib.parse.urlencode({**TOOL, **params})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{BASE}/{endpoint}.fcgi?{q}", timeout=60) as r:
                return r.read().decode()
        except Exception as e:            # transient NCBI throttling / network
            if attempt == 3:
                raise
            print(f"  retry {attempt+1} ({e})", file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("unreachable")

register: dict[str, dict] = {}
summary_rows = []

for key, term in QUERIES.items():
    print(f"[{key}] searching...", file=sys.stderr)
    res = json.loads(eutil("esearch", {"db": "pubmed", "term": term, "retmax": 500, "retmode": "json"}))
    ids = res["esearchresult"]["idlist"]
    count = int(res["esearchresult"]["count"])
    (RAW / f"{key}.esearch.json").write_text(json.dumps({"query": term, "retrieved": TODAY, "result": res}, indent=2))
    summary_rows.append({"query_id": key, "term": term, "total_hits": count, "retrieved_ids": len(ids)})
    time.sleep(0.4)

    for i in range(0, len(ids), 200):
        chunk = ids[i:i+200]
        s = json.loads(eutil("esummary", {"db": "pubmed", "id": ",".join(chunk), "retmode": "json"}))
        (RAW / f"{key}.esummary.{i}.json").write_text(json.dumps(s, indent=2))
        for pmid in chunk:
            doc = s.get("result", {}).get(pmid)
            if not doc:
                continue
            rec = register.setdefault(pmid, {
                "pmid": pmid,
                "title": doc.get("title", ""),
                "journal": doc.get("source", ""),
                "year": (doc.get("pubdate") or "")[:4],
                "pubtypes": doc.get("pubtype", []),
                "doi": next((a["value"] for a in doc.get("articleids", []) if a["idtype"] == "doi"), None),
                "pmc": next((a["value"] for a in doc.get("articleids", []) if a["idtype"] == "pmc"), None),
                "authors": [a["name"] for a in doc.get("authors", [])][:6],
                "found_by": [],
                "retrieval_date": TODAY,
            })
            rec["found_by"].append(key)
        time.sleep(0.4)

json.dump(summary_rows, open("data/metadata/pubmed_query_log.json", "w"), indent=2)
json.dump(list(register.values()), open("data/raw/pubmed/candidate_register.json", "w"), indent=2)
print(f"\nunique PMIDs: {len(register)}")
for r in summary_rows:
    print(f"  {r['query_id']:28s} hits={r['total_hits']:5d} retrieved={r['retrieved_ids']}")
