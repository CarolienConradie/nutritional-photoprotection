"""Retrieve full text for Phase 3b targets that have a PMC record, via NCBI EFetch.

Uses the official API rather than scraping publisher sites. Articles outside the PMC Open
Access subset return metadata only; those are reported as unavailable rather than guessed at.

Body text is kept only where the article's own <permissions> block carries a Creative
Commons licence. Being inside PMC is not a licence: PMC also hosts NIH author manuscripts
whose only statement is "available for text mining ... consistent with the principles of
fair use", which is not a reuse grant. This script previously filtered on nothing but the
presence of a PMCID, so five articles had their full bodies stored with no licence recorded
at all, against a LICENSE file that promised the opposite.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from _ncbi import request_interval, tool_params

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

TOOL = tool_params()
PAUSE = request_interval()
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


XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
CC_URL = re.compile(r"creativecommons\.org/(?:licenses|publicdomain)/([a-z0-9-]+)", re.I)


def licence_of(xml: str) -> str | None:
    """The article's own Creative Commons licence, or None if it does not carry one.

    Read from <permissions><license>, which is the authoritative statement travelling with
    the article, rather than inferred from the fact that PMC served it.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    for lic in root.iter("license"):
        href = lic.get(XLINK_HREF) or lic.get("href") or ""
        blob = f"{href} {' '.join(lic.itertext())}"
        m = CC_URL.search(blob)
        if m:
            slug = m.group(1).lower()
            return "cc0" if slug in {"zero", "cc0"} else f"cc-{slug}"
    return None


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
            # The licence the article states about itself wins over anything Unpaywall
            # inferred about where a copy is hosted.
            licence = licence_of(xml) or v.get("license")
            licensed = bool(licence and licence.startswith("cc"))
            text, has_body = xml_to_text(xml)
            path = RAW / f"{pmid}.txt"
            if not licensed:
                # No Creative Commons grant: keep the record and its licence status, discard
                # the body. Storing it would contradict the project's own LICENSE.
                path.unlink(missing_ok=True)
                manifest[pmid] = {
                    "source": "pmc_efetch", "pmcid": v["pmcid"], "license": licence,
                    "doi": v.get("doi"), "has_body": False, "chars": 0,
                    "skipped": "no Creative Commons licence in the article's permissions block",
                    "retrieved": datetime.datetime.now(datetime.UTC).date().isoformat()}
                print(f"  SKIP {pmid}  licence={licence or 'none'}  {v['title'][:44]}")
                continue
            path.write_text(text)
            n = len(text)
            manifest[pmid] = {"source": "pmc_efetch", "pmcid": v["pmcid"],
                              "license": licence, "doi": v.get("doi"),
                              "text_path": str(path), "chars": n, "has_body": has_body,
                              "retrieved": datetime.datetime.now(datetime.UTC).date().isoformat()}
            flag = "FULL" if has_body and n > 5000 else "META"
            if flag == "FULL":
                got += 1
            print(f"  {flag} {pmid}  {n:>7,} chars  {v['title'][:52]}")
        # Network (OSError) or XML that EFetch returned truncated (ParseError/ValueError).
        except (OSError, ValueError, ET.ParseError) as e:
            print(f"  FAIL {pmid}  {str(e)[:70]}")
        time.sleep(PAUSE)
    MANIFEST.write_text(json.dumps(manifest, indent=2))
    print(f"\nfull bodies retrieved: {got}/{len(targets)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
