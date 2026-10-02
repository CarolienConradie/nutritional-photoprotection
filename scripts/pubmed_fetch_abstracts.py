"""Fetch abstracts + MeSH + publication types for every candidate PMID.

The retry loop and the XML parsing live in src/screening/pubmed.py so that the
living-review job parses newly published records exactly the way the original corpus was
parsed. Verified against the committed XML: re-parsing all 12 responses reproduces every
field of all 2,117 records.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys
import time

from _ncbi import request_interval, tool_params

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.screening.pubmed import chunked, efetch_xml, parse_efetch

TOOL = tool_params()
PAUSE = request_interval()
RAW = pathlib.Path("data/raw/pubmed")
TODAY = datetime.datetime.now(datetime.UTC).date().isoformat()

pmids = [r["pmid"] for r in json.load(open(RAW / "candidate_register.json"))]
print(f"fetching {len(pmids)} abstracts", file=sys.stderr)

records = {}
done = 0
for chunk in chunked(pmids):
    xml = efetch_xml(chunk, tool=TOOL)
    # The raw response is kept so the parse is reproducible without re-querying NCBI.
    (RAW / f"abstracts.{done:05d}.xml").write_text(xml)
    records.update(parse_efetch(xml, retrieved=TODAY))
    done += len(chunk)
    print(f"  {done}/{len(pmids)}", file=sys.stderr)
    time.sleep(PAUSE)

json.dump(records, open(RAW / "abstracts.json", "w"), indent=1)
print(f"abstracts captured: {sum(1 for r in records.values() if r['abstract'])}/{len(records)}")
