"""Map GPL16686 probe GenBank accessions to gene symbols via NCBI ESummary.

RefSeq nuccore titles carry the symbol in parentheses, e.g.
"Homo sapiens tumor necrosis factor (TNF), mRNA", which is a reliable parse. Results are
cached so the annotation runs once.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd
from _ncbi import request_interval, tool_params

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

TOOL = tool_params()
PAUSE = request_interval()
CACHE = pathlib.Path("data/metadata/refseq_symbol_cache.json")
SYMBOL = re.compile(r"\(([A-Z0-9][A-Za-z0-9\-_.@]{0,20})\)[,\s]")


def esummary(accs: list[str]) -> dict:
    """POST rather than GET: a few hundred accessions overflow the URI length limit."""
    body = urllib.parse.urlencode({**TOOL, "db": "nuccore", "id": ",".join(accs),
                                   "retmode": "json"}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(BASE, data=body,
                                         headers={"Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except Exception:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def main() -> int:
    probes = pd.read_csv("data/raw/geo/matrices/GPL16686_probe_map.tsv", sep="\t", dtype=str)
    accs = sorted(set(probes["gb_acc"].dropna()))
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    todo = [a for a in accs if a not in cache]
    print(f"accessions: {len(accs)}, cached: {len(accs)-len(todo)}, to fetch: {len(todo)}")

    for i in range(0, len(todo), 300):
        chunk = todo[i:i+300]
        res = esummary(chunk).get("result", {})
        for uid in res.get("uids", []):
            doc = res.get(uid, {})
            cap, title = doc.get("caption", ""), doc.get("title", "")
            m = SYMBOL.search(title + " ")
            if cap:
                cache[cap] = m.group(1) if m else None
        for a in chunk:
            cache.setdefault(a, None)
        if (i // 300) % 10 == 0:
            CACHE.write_text(json.dumps(cache))
            print(f"  {min(i+300,len(todo))}/{len(todo)}", file=sys.stderr)
        time.sleep(PAUSE)

    CACHE.write_text(json.dumps(cache))
    probes["gene_symbol"] = probes["gb_acc"].map(lambda a: cache.get(a) if isinstance(a, str) else None)
    probes.to_csv("data/raw/geo/matrices/GPL16686_probe_map.tsv", sep="\t", index=False)
    n = probes["gene_symbol"].notna().sum()
    print(f"\nprobes with a gene symbol: {n}/{len(probes)} "
          f"({probes['gene_symbol'].nunique()} distinct genes)")
    for g in ["TNF", "NOS2", "CYP24A1", "VDR", "PTGS2", "IL6", "IL1B", "CDKN1A"]:
        hits = probes.loc[probes.gene_symbol == g, "probe_id"].tolist()
        print(f"  {g:8s} -> {hits if hits else 'not found'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
