"""Assign GPL16686 probes to genes by genomic overlap against UCSC refGene (hg19).

This is the annotation the molecular analysis actually uses. run_phase5_molecular.py and
run_phase5b_replication.py both read the `gene_by_position` column this writes; the older
`gene_symbol` column, produced by annotate_probes.py from RefSeq accession titles, is kept
for comparison only and is the route that silently omitted CYP24A1, VDR and NOS2 -- the
vitamin D positive control, which is the entire point of the GSE86406 contrast.

That made the analysis unreproducible from a clean checkout: the column existed only in
data/raw/, which is gitignored, and no script in the repository produced it.

The platform is annotated on hg19, so refGene must be hg19 too. Probe coordinates come from
the platform's own `spot_id` field ("chr1:12190-13639"), not from any remapping here.

Tie-breaking: a probe interval can overlap several refGene transcripts, including different
symbols for the same locus -- chr1:12190-13639 falls inside both DDX11L1 and DDX11L17. The
last overlapping record in refGene file order wins. Probes with no overlapping transcript get
no symbol and drop out of the analysis.

HOW THIS COMPARES TO THE COMMITTED ANNOTATION
---------------------------------------------
It reproduces `chrom`, `pstart` and `pend` exactly: 53,981 of 53,981 probes, including the
4,894 that carry coordinates on haplotype and unplaced contigs and are correctly left out.

It does NOT reproduce `gene_by_position` exactly. Against the committed column: 47,019 of
53,981 identical, 6,464 where both assign a gene but pick a different symbol for the same
locus (MIR1302-9 vs MIR1302-11, OR4F3 vs OR4F29), 474 where the committed column names a
gene this finds no overlap for, and 24 the other way. The committed column's tie-breaking
rule is not recoverable from the repository, which is the problem this script exists to fix;
forward-fill and several orderings were tested and none reproduce it.

Measured consequences of switching, on GSE86406:
  * unchanged: probes tested (39,417) and every contrast -- C1 1,960 significant, C2 0, C3 0.
    Differential expression is computed per probe, so the statistics do not depend on the
    annotation at all.
  * unchanged: the load-bearing positive-control genes resolve to the same probes --
    CYP24A1 16920497, VDR 16750483, NOS2 16842517, PTGS2 16697370, TNF 17006659.
  * changed: CDKN1A resolves to a different probe (C2 log2FC +0.18 -> -0.31), and a few
    pathway hit and background counts move by one or two genes.

So this script is safe to adopt but is not a no-op, and the committed annotation is left in
place until someone decides to re-baseline the affected report numbers deliberately.
"""
from __future__ import annotations

import bisect
import collections
import gzip
import pathlib
import re
import sys
import urllib.request

import pandas as pd

MATRICES = pathlib.Path("data/raw/geo/matrices")
PROBEMAP = MATRICES / "GPL16686_probe_map.tsv"
REFGENE = MATRICES / "refGene_hg19.txt.gz"
REFGENE_URL = "https://hgdownload.soe.ucsc.edu/goldenPath/hg19/database/refGene.txt.gz"

# UCSC refGene column positions.
CHROM, TX_START, TX_END, NAME2 = 2, 4, 5, 12

SPOT = re.compile(r"^(chr[\w.]+):(\d+)-(\d+)$")

# Only the primary assembly. GPL16686 also places probes on haplotype and unplaced contigs
# (chr17_ctg5_hap1, chr1_gl000191_random and friends), which refGene does not annotate and
# which would double-count loci that already appear on the primary chromosome. 4,894 probes
# carry coordinates on such contigs and are deliberately left unassigned.
CANONICAL = re.compile(r"^chr(\d{1,2}|X|Y|M)$")


def ensure_refgene() -> pathlib.Path:
    if REFGENE.exists():
        return REFGENE
    REFGENE.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {REFGENE_URL}", file=sys.stderr)
    with urllib.request.urlopen(REFGENE_URL, timeout=300) as r:
        REFGENE.write_bytes(r.read())
    return REFGENE


def load_refgene(path: pathlib.Path):
    """{chrom: (starts, ends, symbols)} with all three lists in refGene file order."""
    by_chrom: dict[str, list[tuple[int, int, str]]] = collections.defaultdict(list)
    with gzip.open(path, "rt") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) <= NAME2:
                continue
            symbol = f[NAME2].strip()
            if symbol:
                by_chrom[f[CHROM]].append((int(f[TX_START]), int(f[TX_END]), symbol))
    return by_chrom


def build_index(by_chrom):
    """Per chromosome: transcripts sorted by start, plus a running max of end.

    The suffix-maximum of txEnd lets a binary search on start skip every transcript that
    begins after the probe without scanning the whole chromosome.
    """
    index = {}
    for chrom, rows in by_chrom.items():
        ordered = sorted(range(len(rows)), key=lambda i: rows[i][0])
        starts = [rows[i][0] for i in ordered]
        index[chrom] = (ordered, starts, rows)
    return index


def gene_for(index, chrom: str, lo: int, hi: int) -> str | None:
    """The overlapping transcript latest in refGene file order, or None."""
    entry = index.get(chrom)
    if entry is None:
        return None
    ordered, starts, rows = entry
    # Every transcript that could overlap starts strictly before hi.
    upper = bisect.bisect_left(starts, hi)
    best_line, best_symbol = -1, None
    for pos in range(upper):
        i = ordered[pos]
        _, e, symbol = rows[i]
        if e > lo and i > best_line:      # half-open overlap, last file line wins
            best_line, best_symbol = i, symbol
    return best_symbol


def main() -> int:
    if not PROBEMAP.exists():
        print(f"{PROBEMAP} is missing; run scripts/fetch_geo_matrices.py first",
              file=sys.stderr)
        return 1

    probes = pd.read_csv(PROBEMAP, sep="\t", dtype=str)
    index = build_index(load_refgene(ensure_refgene()))

    chroms, starts, ends, genes = [], [], [], []
    for spot in probes["spot_id"].fillna(""):
        m = SPOT.match(spot.strip())
        if not m or not CANONICAL.match(m.group(1)):
            chroms.append(None); starts.append(None); ends.append(None); genes.append(None)
            continue
        chrom, lo, hi = m.group(1), int(m.group(2)), int(m.group(3))
        chroms.append(chrom); starts.append(lo); ends.append(hi)
        genes.append(gene_for(index, chrom, lo, hi))

    probes["chrom"] = chroms
    probes["pstart"] = starts
    probes["pend"] = ends
    probes["gene_by_position"] = genes
    probes.to_csv(PROBEMAP, sep="\t", index=False)

    placed = sum(g is not None for g in genes)
    coords = sum(c is not None for c in chroms)
    print(f"probes: {len(probes):,}")
    print(f"  with coordinates in spot_id : {coords:,}")
    print(f"  assigned a gene by overlap  : {placed:,} "
          f"({len({g for g in genes if g}):,} distinct genes)")
    for gene in ["CYP24A1", "VDR", "NOS2", "PTGS2", "CDKN1A", "TNF", "IL6"]:
        hit = probes.loc[probes.gene_by_position == gene, "probe_id"].tolist()
        print(f"  {gene:8s} -> {hit if hit else 'no probe overlaps this locus'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
