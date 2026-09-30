"""Retrieve CC-licensed full text for the Phase 3b targets.

Only articles whose Unpaywall best OA location carries a Creative Commons licence are
fetched. Free-to-read-but-unlicensed ("bronze") articles are deliberately skipped: they are
readable by a person but not licensed for automated retrieval and mining.

Stores the raw payload plus a text rendering under data/raw/fulltext/, with a manifest
recording the URL, licence and retrieval date for provenance.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

RAW = pathlib.Path("data/raw/fulltext"); RAW.mkdir(parents=True, exist_ok=True)
SRC = pathlib.Path("data/metadata/fulltext_sources.json")
MANIFEST = pathlib.Path("data/metadata/fulltext_manifest.json")
UA = "NPI-research-bot/0.1 (systematic review; you@example.com)"


def fetch(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read(), r.headers.get("Content-Type", "")


def to_text(pmid: str, blob: bytes, ctype: str) -> tuple[pathlib.Path, int]:
    if blob[:5] == b"%PDF-" or "pdf" in ctype.lower():
        pdf = RAW / f"{pmid}.pdf"; pdf.write_bytes(blob)
        txt = RAW / f"{pmid}.txt"
        subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True,
                       capture_output=True)
        return txt, len(txt.read_text(errors="replace"))
    html = RAW / f"{pmid}.html"; html.write_bytes(blob)
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(blob, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    body = soup.find("article") or soup.find("main") or soup
    text = "\n".join(ln.strip() for ln in body.get_text("\n").splitlines() if ln.strip())
    txt = RAW / f"{pmid}.txt"; txt.write_text(text)
    return txt, len(text)


def main() -> int:
    src = json.loads(SRC.read_text())
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    targets = {p: v for p, v in src.items()
               if (v.get("license") or "").startswith("cc") and v.get("fetch_url")}
    print(f"{len(targets)} CC-licensed targets\n")
    for pmid, v in sorted(targets.items()):
        if pmid in manifest and manifest[pmid].get("chars", 0) > 3000:
            print(f"  {pmid}  cached ({manifest[pmid]['chars']} chars)"); continue
        try:
            blob, ctype = fetch(v["fetch_url"])
            path, n = to_text(pmid, blob, ctype)
            manifest[pmid] = {"url": v["fetch_url"], "license": v["license"],
                              "doi": v.get("doi"), "content_type": ctype,
                              "text_path": str(path), "chars": n,
                              "retrieved": datetime.datetime.now(datetime.UTC).date().isoformat()}
            flag = "OK " if n > 3000 else "THIN"
            print(f"  {flag} {pmid}  {n:>7,} chars  {v['title'][:52]}")
        # Network and file I/O (OSError), a failed pdftotext (SubprocessError), or an
        # undecodable payload (ValueError). Recorded in the manifest, not swallowed.
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            manifest[pmid] = {"url": v["fetch_url"], "license": v["license"],
                              "error": str(e)[:160],
                              "retrieved": datetime.datetime.now(datetime.UTC).date().isoformat()}
            print(f"  FAIL {pmid}  {str(e)[:70]}")
        time.sleep(2.0)
    MANIFEST.write_text(json.dumps(manifest, indent=2))
    ok = sum(1 for v in manifest.values() if v.get("chars", 0) > 3000)
    print(f"\nusable full texts: {ok}/{len(targets)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
