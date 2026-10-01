"""Fetch abstracts + MeSH + publication types for every candidate PMID."""
from __future__ import annotations

import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from _ncbi import request_interval, tool_params

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

TOOL = tool_params()
PAUSE = request_interval()
RAW = pathlib.Path("data/raw/pubmed")
TODAY = datetime.datetime.now(datetime.UTC).date().isoformat()

pmids = [r["pmid"] for r in json.load(open(RAW / "candidate_register.json"))]
print(f"fetching {len(pmids)} abstracts", file=sys.stderr)

def efetch(chunk):
    q = urllib.parse.urlencode({**TOOL, "db": "pubmed", "id": ",".join(chunk),
                                "retmode": "xml", "rettype": "abstract"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"{BASE}/efetch.fcgi?{q}", timeout=120) as r:
                return r.read().decode()
        except Exception as e:
            if attempt == 3: raise
            print(f"  retry {attempt+1} ({e})", file=sys.stderr)
            time.sleep(3 * (attempt + 1))

records = {}
for i in range(0, len(pmids), 200):
    chunk = pmids[i:i+200]
    xml = efetch(chunk)
    (RAW / f"abstracts.{i:05d}.xml").write_text(xml)
    root = ET.fromstring(xml)
    for art in root.iter("PubmedArticle"):
        pmid = art.findtext(".//PMID")
        abstract = " ".join(
            (("" if t.get("Label") in (None, "") else t.get("Label") + ": ") + "".join(t.itertext()))
            for t in art.iter("AbstractText")
        ).strip()
        records[pmid] = {
            "pmid": pmid,
            "title": "".join(art.find(".//ArticleTitle").itertext()) if art.find(".//ArticleTitle") is not None else "",
            "abstract": abstract,
            "mesh": [d.text for d in art.iter("DescriptorName")],
            "pubtypes": [p.text for p in art.iter("PublicationType")],
            "journal": art.findtext(".//Journal/Title") or "",
            "year": art.findtext(".//PubDate/Year") or art.findtext(".//PubDate/MedlineDate") or "",
            "retrieval_date": TODAY,
        }
    print(f"  {i+len(chunk)}/{len(pmids)}", file=sys.stderr)
    time.sleep(PAUSE)

json.dump(records, open(RAW / "abstracts.json", "w"), indent=1)
print(f"abstracts captured: {sum(1 for r in records.values() if r['abstract'])}/{len(records)}")
