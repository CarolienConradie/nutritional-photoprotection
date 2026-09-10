"""Parse a GEO series matrix into an expression table plus a design table.

Kept deliberately separate from the clinical evidence code: molecular results provide
mechanistic context and are never pooled with the MED synthesis.
"""
from __future__ import annotations

import gzip
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SeriesMatrix:
    accession: str
    expression: pd.DataFrame   # probes x samples
    design: pd.DataFrame       # samples x annotation
    series_meta: dict

    @property
    def is_log_scale(self) -> bool:
        """Affy RMA output is log2. A max above ~30 implies linear intensities."""
        return float(np.nanmax(self.expression.values)) < 30.0


def parse_series_matrix(path: str, accession: str) -> SeriesMatrix:
    sample_meta: dict[str, list[list[str]]] = {}
    series_meta: dict[str, list[str]] = {}
    with gzip.open(path, "rt", errors="replace") as f:
        for line in f:
            if line.startswith("!series_matrix_table_begin"):
                break
            if line.startswith("!Sample_"):
                key = line.split("\t")[0][1:]
                vals = [v.strip().strip('"') for v in line.rstrip("\n").split("\t")[1:]]
                sample_meta.setdefault(key, []).append(vals)
            elif line.startswith("!Series_"):
                key = line.split("\t")[0][1:]
                vals = [v.strip().strip('"') for v in line.rstrip("\n").split("\t")[1:]]
                series_meta.setdefault(key, []).extend(vals)
        expr = pd.read_csv(f, sep="\t", index_col=0, na_values=["", "null"])
    expr = expr[~expr.index.astype(str).str.startswith("!")]
    expr.index = expr.index.astype(str)
    expr = expr.apply(pd.to_numeric, errors="coerce")

    gsm = sample_meta["Sample_geo_accession"][0]
    design = pd.DataFrame(index=gsm)
    design["title"] = sample_meta["Sample_title"][0]
    if "Sample_source_name_ch1" in sample_meta:
        design["source"] = sample_meta["Sample_source_name_ch1"][0]
    if "Sample_description" in sample_meta:
        design["description"] = sample_meta["Sample_description"][0]
    for i, ch in enumerate(sample_meta.get("Sample_characteristics_ch1", [])):
        labels = {re.split(r":\s*", v, maxsplit=1)[0] for v in ch if ":" in v}
        name = labels.pop() if len(labels) == 1 else f"characteristic_{i}"
        design[name] = [re.split(r":\s*", v, maxsplit=1)[1] if ":" in v else v for v in ch]

    expr = expr.reindex(columns=[g for g in gsm if g in expr.columns])
    return SeriesMatrix(accession, expr, design.loc[expr.columns], series_meta)


def annotate_gse86406(design: pd.DataFrame) -> pd.DataFrame:
    """Decode the GSE86406 sample titles into an analysable design.

    The titles are easy to misread: ``Skin_SSR_No50KVitD`` does NOT mean unirradiated. The
    source field makes it explicit -- 'SSR, no vitamin D given' -- so every SSR sample is
    irradiated and the ``No`` prefix marks the untreated arm of that dose cohort. All biopsies
    were taken from the 3x MED site at 48 h, which ties this dataset to the clinical scale.
    """
    d = design.copy()
    t = d["title"].astype(str)
    d["irradiated"] = ~t.str.contains("NoSSRcontrol")
    d["treated"] = d["irradiated"] & ~t.str.contains(r"_No(?:placebo|\d+KVitD)", regex=True)

    def dose(x: str) -> float:
        """Vitamin D dose in IU for a TREATED sample. Only ever called for those."""
        m = re.search(r"(\d+)KVitD", x)
        if not m:
            return 0.0                      # placebo arms
        return float(m.group(1)) * 1000

    # Untreated arms received no vitamin D, hence 0.0; unirradiated controls were not part of
    # the dosing design at all, hence NaN rather than a dose of zero.
    d["vitd_dose_iu"] = [dose(x) if tr else 0.0
                         for x, tr in zip(t, d["treated"], strict=True)]
    d.loc[~d["irradiated"], "vitd_dose_iu"] = np.nan

    def group(row):
        if not row["irradiated"]:
            return "unirradiated_control"
        if not row["treated"]:
            return "irradiated_untreated"
        return "irradiated_placebo" if row["vitd_dose_iu"] == 0 else "irradiated_vitaminD"

    d["group"] = d.apply(group, axis=1)
    return d
