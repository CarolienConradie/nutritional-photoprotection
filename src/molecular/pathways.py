"""Curated pathway gene sets for UV-response interpretation.

These are HAND-CURATED representative sets, not MSigDB or GO downloads. They are small,
readable and chosen to match the mechanisms the clinical side of this project cares about, so
that a reader can see exactly which genes drive an enrichment result. They are NOT a
substitute for a genome-wide GO/KEGG analysis, and enrichment computed against them should be
read as "is this named mechanism moving?", not as an unbiased pathway screen.
"""
from __future__ import annotations

from typing import Any

from scipy import stats

PATHWAYS: dict[str, set[str]] = {
    "COX / prostaglandin": {
        "PTGS1", "PTGS2", "PTGES", "PTGES2", "PTGES3", "PTGDS", "PTGIS", "TBXAS1",
        "PTGER1", "PTGER2", "PTGER3", "PTGER4", "PTGDR", "HPGDS", "HPGD", "PLA2G4A",
        "PLA2G2A", "ALOX5", "ALOX12", "ALOX15", "ALOX15B", "LTA4H", "LTC4S",
    },
    "NF-kB signalling": {
        "NFKB1", "NFKB2", "RELA", "RELB", "REL", "NFKBIA", "NFKBIB", "NFKBIE", "IKBKB",
        "IKBKG", "CHUK", "TNFAIP3", "TRAF1", "TRAF2", "TRAF6", "BIRC3", "CXCL8", "CCL20",
    },
    "Inflammatory cytokines": {
        "TNF", "IL1A", "IL1B", "IL6", "IL10", "IL18", "IL23A", "IL17A", "IL36G",
        "CXCL1", "CXCL2", "CXCL8", "CXCL9", "CXCL10", "CCL2", "CCL20", "IL1RN",
    },
    "Oxidative stress response": {
        "NFE2L2", "HMOX1", "NQO1", "GCLC", "GCLM", "TXN", "TXNRD1", "SOD1", "SOD2",
        "CAT", "GPX1", "GPX2", "GPX3", "PRDX1", "PRDX6", "SRXN1", "GSR",
    },
    "DNA damage and repair": {
        "TP53", "CDKN1A", "MDM2", "GADD45A", "GADD45B", "DDB2", "XPC", "XPA", "ERCC1",
        "ERCC2", "ERCC4", "ERCC5", "POLH", "RAD51", "BRCA1", "ATM", "ATR", "CHEK1",
        "CHEK2", "SESN1", "SESN2", "BTG2", "PPM1D",
    },
    "Vitamin D signalling": {
        "VDR", "CYP24A1", "CYP27B1", "CYP2R1", "RXRA", "RXRB", "GC", "CAMP", "DEFB4A",
        "S100G", "TRPV6",
    },
    "Lipid metabolism": {
        "FASN", "SCD", "ELOVL3", "ELOVL5", "ELOVL6", "FADS1", "FADS2", "ACSL1", "ACSL3",
        "SREBF1", "SREBF2", "PPARA", "PPARD", "PPARG", "CPT1A", "ALOX12B", "ALOXE3",
        "PNPLA1", "CERS3", "SPTLC1",
    },
    "Cornified envelope / barrier": {
        "SPRR1A", "SPRR1B", "SPRR2A", "SPRR2B", "SPRR2D", "SPRR2E", "SPRR3", "LCE3D",
        "LCE3E", "LCE1B", "IVL", "FLG", "LOR", "TGM1", "TGM3", "KRT6A", "KRT6B", "KRT6C",
        "KRT16", "KRT17", "S100A7", "S100A8", "S100A9", "PI3", "SERPINB3", "SERPINB4",
    },
    "Dermal extracellular matrix": {
        "COL1A1", "COL1A2", "COL3A1", "COL5A1", "COL6A1", "COL6A2", "COL6A3", "ELN",
        "FBN1", "LUM", "DCN", "POSTN", "CILP", "MMP1", "MMP3", "MMP9", "MMP12",
        "TIMP1", "TIMP2", "TIMP3", "CCDC80",
    },
    "Melanogenesis / pigmentation": {
        "TYR", "TYRP1", "DCT", "MITF", "PMEL", "MLANA", "MC1R", "POMC", "OCA2", "SLC45A2",
    },
}


def enrichment(hits: set[str], background: set[str],
               pathways: dict[str, set[str]] | None = None) -> list[dict[str, Any]]:
    """One-sided Fisher exact test for over-representation of each pathway among hits.

    ``background`` must be the set of genes that were actually testable on the array, not all
    human genes; using the latter inflates every result.
    """
    pathways = pathways or PATHWAYS
    hits = {g for g in hits if g in background}
    rows: list[dict[str, Any]] = []
    for name, genes in pathways.items():
        in_bg = genes & background
        if len(in_bg) < 3:
            rows.append({"pathway": name, "n_in_background": len(in_bg), "skipped": True})
            continue
        a = len(hits & in_bg)                      # hit and in pathway
        b = len(hits) - a                          # hit, not in pathway
        c = len(in_bg) - a                         # not hit, in pathway
        d = len(background) - len(hits) - c        # neither
        odds, p = stats.fisher_exact([[a, b], [c, d]], alternative="greater")
        rows.append({"pathway": name, "genes_in_pathway": len(in_bg), "hits_in_pathway": a,
                     "expected": round(len(in_bg) * len(hits) / max(len(background), 1), 2),
                     "odds_ratio": None if odds == float("inf") else round(float(odds), 2),
                     "p_value": float(p), "skipped": False,
                     "hit_genes": sorted(hits & in_bg)})
    tested = [r for r in rows if not r["skipped"]]
    # These rows hold mixed value types, so the p-values are read back as float explicitly
    # rather than relying on what came out of the dict.
    ps = sorted(range(len(tested)), key=lambda i: float(tested[i]["p_value"]))
    n = len(tested)
    prev = 1.0
    for rank, i in enumerate(reversed(ps), 1):
        q = min(prev, float(tested[i]["p_value"]) * n / (n - rank + 1))
        tested[i]["adjusted_p_value"] = prev = q
    return sorted(rows, key=lambda r: (bool(r["skipped"]), float(r.get("p_value", 1.0))))
