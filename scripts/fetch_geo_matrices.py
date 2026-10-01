"""Download the GEO series matrices, platform annotations and refGene build hg19.

The README says raw downloads are not committed because every one is re-fetchable. That was
true of the PubMed corpus and untrue of the molecular inputs: data/raw/geo/matrices/ held the
three series matrices, three platform probe maps and refGene_hg19.txt.gz that the whole
molecular chapter reads, and nothing in the repository fetched any of them. A clean checkout
could not run Phase 5 or Phase 5b at all.

Everything here is a public NCBI or UCSC download over anonymous HTTPS. No key, no account.
Roughly 45 MB in total; already-present files are skipped, so re-running is cheap.

The probe maps are built from each platform's own annotation table: probe id, the GenBank
accession, and the `spot_id` giving the probe's genomic interval on the platform's build.
scripts/annotate_probes_by_position.py then turns those intervals into gene symbols.
"""
from __future__ import annotations

import gzip
import io
import pathlib
import sys
import urllib.request

import pandas as pd

OUT = pathlib.Path("data/raw/geo/matrices")

SERIES = ["GSE86406", "GSE22083", "GSE45493"]
PLATFORMS = ["GPL16686", "GPL96", "GPL6480"]
REFGENE_URL = "https://hgdownload.soe.ucsc.edu/goldenPath/hg19/database/refGene.txt.gz"

# The probe-id, accession and coordinate columns are spelled differently per platform.
ID_COLS = ("ID",)
ACC_COLS = ("GB_ACC", "GB_LIST", "GB_RANGE", "RepresentativePublicID")
SPOT_COLS = ("SPOT_ID", "CHROMOSOMAL_LOCATION", "GB_RANGE")


def _stem(acc: str) -> str:
    """GEO's FTP tree buckets accessions: GSE86406 -> GSE86nnn."""
    digits = "".join(c for c in acc if c.isdigit())
    return f"{acc[:3]}{digits[:-3]}nnn" if len(digits) > 3 else f"{acc[:3]}nnn"


def download(url: str, dest: pathlib.Path) -> bool:
    """Fetch url to dest unless dest already exists. True if a download happened."""
    if dest.exists():
        print(f"  have {dest.name}")
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  fetching {dest.name} ...", end=" ", flush=True)
    with urllib.request.urlopen(url, timeout=600) as r:
        dest.write_bytes(r.read())
    print(f"{dest.stat().st_size / 1e6:.1f} MB")
    return True


def series_matrix(acc: str) -> None:
    download(
        f"https://ftp.ncbi.nlm.nih.gov/geo/series/{_stem(acc)}/{acc}/matrix/"
        f"{acc}_series_matrix.txt.gz",
        OUT / f"{acc}_series_matrix.txt.gz")


def probe_map(gpl: str) -> None:
    """Build {gpl}_probe_map.tsv from the platform annotation table."""
    dest = OUT / f"{gpl}_probe_map.tsv"
    if dest.exists():
        print(f"  have {dest.name}")
        return
    raw = OUT / f"{gpl}.annot.gz"
    download(f"https://ftp.ncbi.nlm.nih.gov/geo/platforms/{_stem(gpl)}/{gpl}/annot/"
             f"{gpl}.annot.gz", raw)

    # The annotation file is SOFT: commented preamble, then a tab-separated table.
    with gzip.open(raw, "rt", errors="replace") as fh:
        lines = [ln for ln in fh if not ln.startswith(("^", "!", "#"))]
    table = pd.read_csv(io.StringIO("".join(lines)), sep="\t", dtype=str, low_memory=False)

    def pick(candidates):
        return next((c for c in candidates if c in table.columns), None)

    id_col, acc_col, spot_col = pick(ID_COLS), pick(ACC_COLS), pick(SPOT_COLS)
    if id_col is None:
        print(f"  ! {gpl}: no recognised probe-id column in {list(table.columns)[:8]}",
              file=sys.stderr)
        return
    out = pd.DataFrame({
        "probe_id": table[id_col],
        "gb_acc": table[acc_col] if acc_col else None,
        "spot_id": table[spot_col] if spot_col else None,
        "gene_symbol": table["Gene symbol"] if "Gene symbol" in table.columns else None,
    })
    out.to_csv(dest, sep="\t", index=False)
    print(f"  wrote {dest.name}: {len(out):,} probes")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    print("series matrices")
    for acc in SERIES:
        series_matrix(acc)
    print("platform annotations")
    for gpl in PLATFORMS:
        probe_map(gpl)
    print("reference annotation")
    download(REFGENE_URL, OUT / "refGene_hg19.txt.gz")
    print("\nNext: python3 scripts/annotate_probes_by_position.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
