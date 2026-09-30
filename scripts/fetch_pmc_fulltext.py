"""Retrieve full text for Phase 3b targets that have a PMC record, via NCBI EFetch.

Uses the official API rather than scraping publisher sites. Articles outside the PMC Open
Access subset return metadata only; those are reported as unavailable rather than guessed at.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
TOOL = {"tool": "nutritional-photoprotection", "email": "you@example.com"}
RAW = pathlib.Path("data/raw/fulltext"); RAW.mkdir(parents=True, exist_ok=True)
SRC = pathlib.Path("data/metadata/fulltext_sources.json")
MANIFEST = pathlib.Path("data/metadata/fulltext_manifest.json")

SECTION_HINT = ("abstract", "methods", "results", "discussion", "conclusion", "materials")


def efetch_pmc(pmcid: str) -> str:
    q = urllib.parse.urlencode({**TOOL, "db": "pmc", "id": pmcid.replace("PMC", ""),
                                "retmode": "xml"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{BASE}?{q}", timeout=90) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def xml_to_text(xml: str) -> tuple[str, bool]:
    """Return (text, has_body). has_body is False when only metadata came back."""
    root = ET.fromstring(xml)
    body = root.find(".//body")
    parts = []
    for ab in root.iter("abstract"):
        parts.append("ABSTRACT\n" + " ".join(ab.itertext()).strip())
    if body is not None:
        for sec in body.iter("sec"):
            title = sec.findtext("title") or ""
            txt = " ".join(sec.itertext()).strip()
            if txt:
                parts.append((title.upper() + "\n" if title else "") + txt)
        if not any(body.iter("sec")):
            parts.append(" ".join(body.itertext()).strip())
    # tables carry the MED numbers, so keep them
    for tw in root.iter("table-wrap"):
        lab = tw.findtext("label") or "TABLE"
        cap = " ".join(tw.find("caption").itertext() if tw.find("caption") is not None else [])
        rows = []
        for tr in tw.iter("tr"):
            cells = [" ".join(c.itertext()).strip() for c in tr]
            rows.append(" | ".join(cells))
        parts.append(f"\n=== {lab}: {cap.strip()} ===\n" + "\n".join(rows))
    return "\n\n".join(p for p in parts if p.strip()), body is not None


def main() -> int:
    src = json.loads(SRC.read_text())
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    targets = {p: v for p, v in src.items() if v.get("pmcid")}
    print(f"{len(targets)} targets with a PMC record\n")
    got = 0
    for pmid, v in sorted(targets.items()):
        try:
            xml = efetch_pmc(v["pmcid"])
            (RAW / f"{pmid}.pmc.xml").write_text(xml)
            text, has_body = xml_to_text(xml)
            path = RAW / f"{pmid}.txt"
            path.write_text(text)
            n = len(text)
            manifest[pmid] = {"source": "pmc_efetch", "pmcid": v["pmcid"],
                              "license": v.get("license"), "doi": v.get("doi"),
                              "text_path": str(path), "chars": n, "has_body": has_body,
                              "retrieved": datetime.datetime.now(datetime.UTC).date().isoformat()}
            flag = "FULL" if has_body and n > 5000 else "META"
            if flag == "FULL":
                got += 1
            print(f"  {flag} {pmid}  {n:>7,} chars  {v['title'][:52]}")
        # Network (OSError) or XML that EFetch returned truncated (ParseError/ValueError).
        except (OSError, ValueError, ET.ParseError) as e:
            print(f"  FAIL {pmid}  {str(e)[:70]}")
        time.sleep(0.5)
    MANIFEST.write_text(json.dumps(manifest, indent=2))
    print(f"\nfull bodies retrieved: {got}/{len(targets)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
