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

from _ncbi import request_interval, tool_params

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.screening.queries import QUERIES

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
RAW = pathlib.Path("data/raw/pubmed")
RAW.mkdir(parents=True, exist_ok=True)
TODAY = datetime.datetime.now(datetime.UTC).date().isoformat()

TOOL = tool_params()
PAUSE = request_interval()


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

PAGE = 500          # ESearch's practical retmax per request
MAX_IDS = 5000      # a query returning more than this is too broad to be a recall check


def esearch_all(term: str) -> tuple[list[str], int, dict]:
    """Every matching PMID, paging with retstart rather than stopping at the first retmax.

    A single retmax=500 request silently capped recall: q11_reviews matched 512 records and
    kept 500, and the gap search's g08 matched 506 and kept 300 -- 41% of the hits for a
    query whose whole purpose was checking recall. The cap was disclosed in the PRISMA
    output but never lifted.
    """
    ids: list[str] = []
    first: dict = {}
    while True:
        res = json.loads(eutil("esearch", {"db": "pubmed", "term": term, "retmax": PAGE,
                                           "retstart": len(ids), "retmode": "json"}))
        result = res.get("esearchresult", {})
        if "ERROR" in result or "idlist" not in result:
            raise RuntimeError(f"ESearch returned no idlist for {term!r}: "
                               f"{result.get('ERROR', result)}")
        first = first or res
        page = result["idlist"]
        ids.extend(page)
        total = int(result["count"])
        if len(ids) >= total or not page or len(ids) >= MAX_IDS:
            if len(ids) < total:
                print(f"  WARNING: stopped at {len(ids)} of {total} hits (MAX_IDS)",
                      file=sys.stderr)
            return ids, total, first
        time.sleep(PAUSE)


for key, term in QUERIES.items():
    print(f"[{key}] searching...", file=sys.stderr)
    ids, count, res = esearch_all(term)
    (RAW / f"{key}.esearch.json").write_text(json.dumps(
        {"query": term, "retrieved": TODAY, "retrieved_ids": len(ids), "total_hits": count,
         "idlist": ids, "result": res}, indent=2))
    summary_rows.append({"query_id": key, "term": term, "total_hits": count, "retrieved_ids": len(ids)})
    time.sleep(PAUSE)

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
        time.sleep(PAUSE)

json.dump(summary_rows, open("data/metadata/pubmed_query_log.json", "w"), indent=2)
json.dump(list(register.values()), open("data/raw/pubmed/candidate_register.json", "w"), indent=2)
print(f"\nunique PMIDs: {len(register)}")
for r in summary_rows:
    print(f"  {r['query_id']:28s} hits={r['total_hits']:5d} retrieved={r['retrieved_ids']}")
