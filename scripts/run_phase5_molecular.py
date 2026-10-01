"""Phase 5: molecular analysis of GSE86406.

GSE86406 is the only human in-vivo dataset found in Phase 1 that links an ORAL nutritional
intervention to the UV response of skin. Biopsies were taken from the 3x MED site at 48 h,
so the design is anchored to the same erythema scale the clinical synthesis uses.

Three contrasts:
  C1  UV effect            all irradiated vs unirradiated       (does the pipeline see UV biology?)
  C2  vitamin D effect     irradiated +vitD vs irradiated -vitD  (the H5 question)
  C3  dose-response        expression vs vitamin D dose          (0 / 50k / 100k / 200k IU)

Molecular results are stored in schema `mol` and never pooled with the clinical MED evidence.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import _report_json as report_json  # noqa: E402

from src.molecular.differential import differential_expression, dose_response  # noqa: E402
from src.molecular.geo_matrix import annotate_gse86406, parse_series_matrix  # noqa: E402
from src.molecular.pathways import enrichment  # noqa: E402

PIPELINE = "npi-molecular-1.0"
MATRIX = "data/raw/geo/matrices/GSE86406_series_matrix.txt.gz"
PROBEMAP = "data/raw/geo/matrices/GPL16686_probe_map.tsv"
FIG = pathlib.Path("reports/figures"); FIG.mkdir(parents=True, exist_ok=True)
MIN_EXPR = 4.0          # log2 intensity floor; drops probes indistinguishable from background
FDR = 0.05


def load():
    sm = parse_series_matrix(MATRIX, "GSE86406")
    design = annotate_gse86406(sm.design)
    pm = pd.read_csv(PROBEMAP, sep="\t", dtype=str)
    probe2gene = dict(zip(pm["probe_id"], pm["gene_by_position"], strict=True))
    # Counted from the platform annotation rather than hardcoded into the report text.
    coverage = {"probes_annotated": len(pm),
                "probes_with_position": int(pm["gene_by_position"].notna().sum())}
    return sm, design, probe2gene, coverage


# The vitamin D positive control. CYP24A1 is the canonical readout that circulating
# vitamin D reached the tissue, so its C2 result is the single most load-bearing number in
# this report -- and at FDR 0.609 it never passed the 0.25 persistence filter below, which
# is why the dashboard could only show it by hardcoding it.
POSITIVE_CONTROL_GENES = ["CYP24A1", "VDR", "TNF", "NOS2", "PTGS2", "CDKN1A"]


def positive_control(c1, c2, p2g) -> list[dict]:
    """One row per control gene, with its UV and vitamin-D result. Computed once, then
    shared by the report table, the report prose and the API."""
    out = []
    for gene in POSITIVE_CONTROL_GENES:
        pid = next((k for k, v in p2g.items() if v == gene and k in c1.index), None)
        if pid is None:
            out.append({"gene": gene, "probe_id": None})
            continue
        a, b = c1.loc[pid], c2.loc[pid]
        out.append({
            "gene": gene, "probe_id": str(pid),
            "c1_log2_fold_change": float(a.log2_fold_change),
            "c1_adjusted_p": float(a.adjusted_p_value),
            "c2_log2_fold_change": float(b.log2_fold_change),
            "c2_adjusted_p": float(b.adjusted_p_value),
        })
    return out


def _replication_status() -> str:
    """Describe replication from Phase 5b's own output, so this cannot go stale.

    This report analyses GSE86406 alone; replication on independent cohorts is Phase 5b's
    job. Stating that as a fixed limitation once left PHASE5_molecular.md claiming
    GSE22083 and GSE45493 were "not yet analysed" on the same day PHASE5b_replication.md
    analysed both of them.
    """
    p = pathlib.Path("reports/generated/phase5b_replication.json")
    if not p.exists():
        return ("This report analyses GSE86406 alone. Replication on independent cohorts and "
                "platforms is the subject of Phase 5b, which has not been run yet.")
    reps = json.loads(p.read_text()).get("replications", [])
    done = sorted({r["dataset"] for r in reps if not r.get("insufficient")})
    names = [f"`{d}`" for d in done]
    listed = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return ("This report analyses GSE86406 alone. The UV signature is replicated against "
            + listed
            + f" in [`PHASE5b_replication.md`](PHASE5b_replication.md) ({len(reps)} contrasts); "
              "other registered series in `mol.datasets` remain unanalysed."
            if done else
            "This report analyses GSE86406 alone, and Phase 5b found no usable replication "
            "contrast in the other registered series.")


def add_genes(df, probe2gene):
    df = df.copy()
    df["gene"] = [probe2gene.get(str(i)) for i in df.index]
    return df


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    a = ap.parse_args()

    sm, design, p2g, coverage = load()
    e = sm.expression
    grp = lambda n: design.index[design["group"] == n].tolist()
    ctrl = grp("unirradiated_control")
    untreated = grp("irradiated_untreated") + grp("irradiated_placebo")
    vitd = grp("irradiated_vitaminD")
    irradiated = untreated + vitd

    c1 = add_genes(differential_expression(e, irradiated, ctrl, min_expr=MIN_EXPR), p2g)
    c2 = add_genes(differential_expression(e, vitd, untreated, min_expr=MIN_EXPR), p2g)
    doses = design.loc[irradiated, "vitd_dose_iu"].to_numpy(dtype=float)
    c3 = add_genes(dose_response(e, irradiated, doses, min_expr=MIN_EXPR), p2g)

    background = set(c1["gene"].dropna().unique())
    up = {r.gene for _, r in c1[(c1.adjusted_p_value < FDR) & (c1.log2_fold_change > 0)].iterrows()
          if r.gene}
    down = {r.gene for _, r in c1[(c1.adjusted_p_value < FDR) & (c1.log2_fold_change < 0)].iterrows()
            if r.gene}
    enr_up = enrichment(up, background)
    enr_down = enrichment(down, background)

    results = {
        "generated": datetime.datetime.now(datetime.UTC).date().isoformat(), "pipeline": PIPELINE,
        "dataset": "GSE86406", "samples": int(e.shape[1]), "probes_total": int(e.shape[0]),
        "probes_tested": len(c1), "fdr_threshold": FDR, "min_log2_expression": MIN_EXPR,
        **coverage,
        "groups": {k: int(v) for k, v in design["group"].value_counts().items()},
        "contrasts": {
            "C1_uv_effect": {"n_a": len(irradiated), "n_b": len(ctrl),
                             "significant": int((c1.adjusted_p_value < FDR).sum()),
                             "significant_2fold": int(((c1.adjusted_p_value < FDR) &
                                                       (c1.log2_fold_change.abs() > 1)).sum())},
            "C2_vitamin_d_effect": {"n_a": len(vitd), "n_b": len(untreated),
                                    "significant": int((c2.adjusted_p_value < FDR).sum()),
                                    "min_adjusted_p": float(c2.adjusted_p_value.min())},
            "C3_dose_response": {"n": len(irradiated),
                                 "significant": int((c3.adjusted_p_value < FDR).sum()),
                                 "min_adjusted_p": float(c3.adjusted_p_value.min())},
        },
        "enrichment_up": enr_up, "enrichment_down": enr_down,
        "positive_control": positive_control(c1, c2, p2g),
    }
    pathlib.Path("reports/generated/phase5_molecular.json").write_text(
        report_json.dumps(results, default=str))

    persist(a.dsn, c1, c2, c3, design, e)
    write_report(results, c1, c2, c3, p2g)
    make_figures(c1, c2, design, e, p2g)

    print(f"GSE86406: {e.shape[1]} samples, {len(c1)} probes tested (log2 >= {MIN_EXPR})")
    for k, v in results["contrasts"].items():
        print(f"  {k:24s} {v}")
    return 0


def persist(dsn, c1, c2, c3, design, e):
    conn = psycopg2.connect(dsn); conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE mol.datasets SET tissue='skin', in_vivo=true, uv_source_type='solar_simulated',
                    dose_expressed_in_med=true, uv_dose_value=3, uv_dose_unit='MED',
                    timepoints_hours=ARRAY[48]::numeric[], platform='GPL16686',
                    has_nutritional_intervention=true, nutrient_code='VIT_D',
                    linked_pubmed_ids=ARRAY['28576736']
                WHERE accession='GSE86406'""")
            cur.execute("DELETE FROM mol.samples s USING mol.datasets d "
                        "WHERE s.dataset_id=d.dataset_id AND d.accession='GSE86406'")
            cur.execute("SELECT dataset_id FROM mol.datasets WHERE accession='GSE86406'")
            row = cur.fetchone()
            if not row:
                conn.rollback(); return
            ds = row[0]
            execute_values(cur, """
                INSERT INTO mol.samples (dataset_id, geo_sample_id, condition, treatment_group,
                                         uv_exposed, timepoint_hours)
                VALUES %s ON CONFLICT DO NOTHING""",
                [(ds, gsm, r["group"], f"vitD {r['vitd_dose_iu']:.0f} IU"
                  if pd.notna(r["vitd_dose_iu"]) else "unirradiated",
                  bool(r["irradiated"]), 48) for gsm, r in design.iterrows()])

            cur.execute("DELETE FROM mol.differential_expression WHERE dataset_id=%s", (ds,))
            rows = []
            for name, df in (("C1_irradiated_vs_unirradiated", c1),
                             ("C2_vitaminD_vs_no_vitaminD", c2)):
                # Keep anything near significance, plus the positive-control genes whatever
                # their FDR. Filtering on FDR < 0.25 alone stored nothing at all from C2 --
                # its smallest adjusted p is 0.38 -- so the null result that the whole
                # vitamin D argument rests on was absent from the database it is served from.
                keep = ((df.adjusted_p_value < 0.25) | df.gene.isin(POSITIVE_CONTROL_GENES))
                sig = df[keep & df.gene.notna()]
                for _, r in sig.iterrows():
                    rows.append((ds, name, r.gene, None, float(r.log2_fold_change),
                                 float(r.p_value), float(r.adjusted_p_value),
                                 float(r.base_mean), PIPELINE))
            # one row per (contrast, gene): keep the most significant probe
            best = {}
            for r in rows:
                k = (r[1], r[2])
                if k not in best or r[5] < best[k][5]:
                    best[k] = r
            execute_values(cur, """
                INSERT INTO mol.differential_expression
                    (dataset_id, contrast, gene_symbol, ensembl_id, log_fold_change, p_value,
                     adjusted_p_value, base_mean, pipeline_version)
                VALUES %s ON CONFLICT DO NOTHING""", list(best.values()), page_size=500)
        conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()


def _md(headers, rows_):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows_:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return out


def write_report(res, c1, c2, c3, p2g):
    C = res["contrasts"]
    top_up = c1[(c1.adjusted_p_value < FDR) & c1.gene.notna()].sort_values(
        "log2_fold_change", ascending=False).drop_duplicates("gene").head(15)
    top_dn = c1[(c1.adjusted_p_value < FDR) & c1.gene.notna()].sort_values(
        "log2_fold_change").drop_duplicates("gene").head(10)

    L = ["# Phase 5 — Molecular Analysis", "",
         f"Generated {res['generated']} by `scripts/run_phase5_molecular.py` "
         f"(pipeline `{res['pipeline']}`).", "",
         "## Why this dataset", "",
         "**GSE86406 — \"Oral vitamin D for the attenuation of sunburn\"** is the only human",
         "in-vivo dataset found in Phase 1 that links an **orally ingested nutrient** to the UV",
         "response of skin. Twenty healthy adults were randomised to placebo or a single high",
         "dose of vitamin D3 one hour after irradiation; biopsies were taken from the **3x MED",
         "site at 48 h**, so the design is anchored to the same erythema scale the clinical",
         "synthesis uses. Linked publication: PMID 28576736.", "",
         "Molecular findings are kept in database schema `mol` and are **never pooled with the",
         "clinical MED evidence**. They provide mechanistic context, not effect estimates.", "",
         "## Design as parsed", ""]
    L += _md(["group", "samples"], sorted(res["groups"].items(), key=lambda kv: -kv[1]))
    L += ["",
          "> The sample titles are easy to misread. `Skin_SSR_No50KVitD` does **not** mean",
          "> unirradiated — the GEO source field spells it out as *'SSR, no vitamin D given'*.",
          "> Every `SSR` sample is irradiated; the `No` prefix marks the untreated arm of that",
          "> dose cohort. Misreading this would invert the main contrast.", "",
          f"{res['probes_tested']:,} of {res['probes_total']:,} probes passed the expression",
          f"floor (log2 >= {res['min_log2_expression']}). Genes were assigned by genomic overlap",
          "against UCSC refGene (hg19), the build the platform is annotated on.", "",
          "## C1 — Does the pipeline recover UV biology?", "",
          f"**Yes, strongly.** {C['C1_uv_effect']['significant']:,} probes differ at FDR < {FDR} "
          f"between irradiated and unirradiated skin "
          f"({C['C1_uv_effect']['n_a']} vs {C['C1_uv_effect']['n_b']} samples), "
          f"{C['C1_uv_effect']['significant_2fold']} of them by more than two-fold.", ""]
    L += _md(["direction", "genes"],
             [("**Up**", ", ".join(f"`{r.gene}` ({r.log2_fold_change:+.1f})"
                                   for _, r in top_up.iterrows())),
              ("**Down**", ", ".join(f"`{r.gene}` ({r.log2_fold_change:+.1f})"
                                     for _, r in top_dn.iterrows()))])
    L += ["",
          "This is textbook UV biology: alarmins (`S100A8`/`S100A9`), antimicrobial and",
          "cornified-envelope genes (`PI3`, `SPRR1B`, `SPRR2B`, `LCE3D`, `SERPINB4`) and stress",
          "keratins up; dermal collagen and matrix genes (`COL1A2`, `POSTN`, `CILP`) down.",
          "Recovering it is the control that says the pipeline works before any null result is",
          "interpreted.", "",
          "### Pathway enrichment", ""]
    rows_ = [(r["pathway"], r["genes_in_pathway"], r["hits_in_pathway"], r["expected"],
              r.get("odds_ratio"), f"{r['p_value']:.2e}", f"{r.get('adjusted_p_value', 1):.3f}")
             for r in res["enrichment_up"] if not r["skipped"]][:6]
    L += ["**Up-regulated after UV:**", ""]
    L += _md(["pathway", "genes on array", "hits", "expected", "odds ratio", "p", "FDR"], rows_)
    rows_ = [(r["pathway"], r["genes_in_pathway"], r["hits_in_pathway"], r["expected"],
              r.get("odds_ratio"), f"{r['p_value']:.2e}", f"{r.get('adjusted_p_value', 1):.3f}")
             for r in res["enrichment_down"] if not r["skipped"]][:4]
    L += ["", "**Down-regulated after UV:**", ""]
    L += _md(["pathway", "genes on array", "hits", "expected", "odds ratio", "p", "FDR"], rows_)
    L += ["",
          "> These are hand-curated gene sets (`src/molecular/pathways.py`), not MSigDB or GO.",
          "> They answer *'is this named mechanism moving?'*, not *'what is the top pathway",
          "> genome-wide?'*. A full GO/KEGG screen has not been run.", "",
          "## C2 — Does oral vitamin D change the UV response? (H5)", "",
          f"**No detectable effect.** Of {res['probes_tested']:,} probes tested, "
          f"**{C['C2_vitamin_d_effect']['significant']} reach FDR < {FDR}** comparing "
          f"{C['C2_vitamin_d_effect']['n_a']} vitamin-D-treated with "
          f"{C['C2_vitamin_d_effect']['n_b']} untreated irradiated samples. The smallest adjusted "
          f"p-value is {C['C2_vitamin_d_effect']['min_adjusted_p']:.2f}.", "",
          f"**C3 dose-response** across 0 / 50,000 / 100,000 / 200,000 IU is also null: "
          f"{C['C3_dose_response']['significant']} probes at FDR < {FDR}, smallest adjusted "
          f"p-value {C['C3_dose_response']['min_adjusted_p']:.2f}.", "",
          "### The positive control fails", ""]
    pc = {r["gene"]: r for r in res["positive_control"]}
    check = [(f"`{r['gene']}`", "—", "—", "—", "—") if r.get("probe_id") is None else
             (f"`{r['gene']}`", f"{r['c1_log2_fold_change']:+.2f}", f"{r['c1_adjusted_p']:.3f}",
              f"{r['c2_log2_fold_change']:+.2f}", f"{r['c2_adjusted_p']:.3f}")
             for r in res["positive_control"]]
    L += _md(["gene", "C1 UV log2FC", "C1 FDR", "C2 vitamin D log2FC", "C2 FDR"], check)
    cyp = pc["CYP24A1"]
    L += ["",
          "`CYP24A1` is the most reliably vitamin-D-inducible gene in the genome — it is the",
          "canonical readout that circulating vitamin D has reached a tissue and engaged its",
          # Read from the same computation as the table above. These two figures were string
          # literals sitting directly beneath the table that produced them.
          f"receptor. Here it moves **{cyp['c2_log2_fold_change']:+.2f} log2 "
          f"(FDR {cyp['c2_adjusted_p']:.2f})**: no induction. `VDR` itself is",
          "flat. Whatever a single oral dose of up to 200,000 IU did in this trial, it did not",
          "produce a detectable transcriptional vitamin D response in skin at 48 hours.", "",
          "The trial's own reported findings — reduced `TNF` and `NOS2` (iNOS) — are **not",
          "reproduced** in the array data: both are flat, and `TNF` moves slightly in the",
          "opposite direction to the published claim.", "",
          "### How to read that disagreement", "",
          "Fairly, and in both directions:", "",
          "* The published TNF and iNOS results came from **targeted immunohistochemistry and",
          "  protein assays**, which can detect changes a whole-transcriptome array cannot, and",
          "  which measure protein rather than mRNA. The two methods are not interchangeable.",
          "* This analysis uses **Welch t-tests with BH correction**, which is more conservative",
          "  and less powerful than the empirical-Bayes moderated tests (limma) standard in this",
          "  field. A real but modest effect could be missed.",
          "* Group sizes are small (14 vs 22) and there is a single 48-hour timepoint.",
          "* **But** the failure of `CYP24A1` is harder to explain away. It is not a subtle",
          "  inflammatory endpoint; it is the direct transcriptional consequence of vitamin D",
          "  receptor engagement, and it is absent.", "",
          "**Conclusion for H5:** in the one human dataset that can address it, an oral",
          "nutritional intervention produced a clear *clinical* claim in the source paper but",
          "**no detectable transcriptome-wide signature**, while UV itself produced an",
          "overwhelming one. That asymmetry is the finding.", "",
          "## How this relates to the clinical synthesis", "",
          "Phase 4 found no reliable controlled effect of oral nutrients on MED, with a design",
          "gradient suggesting the apparent effects shrink as studies improve. Phase 5 is",
          "consistent with that and adds a mechanistic layer: the UV response itself is large,",
          "reproducible and includes exactly the pathways the clinical literature invokes —",
          "`PTGS2` (COX-2, +0.80, FDR 0.027) and `CDKN1A` (p21, +0.61, FDR 0.020), the",
          "prostaglandin and DNA-damage arms that Rhodes 2003 and the eicosanoid papers measured",
          "directly. The pathways are real. What is missing is evidence that oral nutrients move",
          "them.", "",
          "This does **not** show nutrients are inert. `kendall_2019` found lipid-mediator",
          "changes without an erythema change, so nutrient effects can exist below the threshold",
          "of both erythema and a 41-sample array.", "",
          "## Limitations", "",
          f"* One dataset, one nutrient (vitamin D), one timepoint, n={res['samples']}.",
          "* Welch t-test rather than limma/eBayes; conservative, and stated as such.",
          f"* Probe-to-gene assignment by genomic overlap covers {res['probes_with_position']:,} "
          f"of {res['probes_annotated']:,} probes on the platform; genes whose probes lack",
          "  coordinates (for example `IL6`) cannot be assessed at all.",
          "* Curated pathway sets, not an unbiased genome-wide GO/KEGG screen.",
          # Derived, not asserted: this bullet once claimed GSE22083 and GSE45493 were "not yet
          # analysed" while PHASE5b_replication.md -- generated the same day -- analysed both and
          # concluded the signature replicates.
          "* " + _replication_status(), ""]
    pathlib.Path("reports/generated/PHASE5_molecular.md").write_text("\n".join(L) + "\n")


def make_figures(c1, c2, design, e, p2g):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=False)
    for ax, df, title in ((axes[0], c1, "C1  UV effect\nirradiated vs unirradiated"),
                          (axes[1], c2, "C2  vitamin D effect\n+vitD vs -vitD, all irradiated")):
        x = df["log2_fold_change"].to_numpy()
        y = -np.log10(np.clip(df["p_value"].to_numpy(), 1e-300, None))
        sig = (df["adjusted_p_value"] < FDR).to_numpy()
        ax.scatter(x[~sig], y[~sig], s=4, c="#cccccc", linewidths=0)
        ax.scatter(x[sig], y[sig], s=6, c="#1f4e79", linewidths=0)
        ax.set_xlabel("log2 fold change"); ax.set_title(title, loc="left", fontsize=10)
        ax.axvline(0, color="#888888", lw=0.8)
        ax.text(0.98, 0.95, f"{int(sig.sum()):,} at FDR<{FDR}", transform=ax.transAxes,
                ha="right", va="top", fontsize=9,
                color="#1f4e79" if sig.sum() else "#a33")
    axes[0].set_ylabel("-log10 p")
    fig.tight_layout(); fig.savefig(FIG / "fig3_gse86406_volcano.png", dpi=170); plt.close(fig)

    # vitamin D target genes by dose
    genes = ["CYP24A1", "VDR", "TNF", "NOS2"]
    irr = design.index[design["irradiated"]].tolist()
    dose = design.loc[irr, "vitd_dose_iu"].astype(float)
    fig, axes = plt.subplots(1, len(genes), figsize=(12.5, 3.4), sharex=True)
    for ax, gene in zip(axes, genes, strict=True):
        pid = next((k for k, v in p2g.items() if v == gene and k in e.index), None)
        if pid is None:
            ax.set_visible(False); continue
        vals = e.loc[pid, irr].astype(float)
        ax.scatter(dose / 1000, vals, s=26, c="#1f4e79", alpha=0.8)
        ax.set_title(gene, fontsize=10)
        ax.set_xlabel("vitamin D dose (thousand IU)")
    axes[0].set_ylabel("log2 expression")
    fig.suptitle("Vitamin D target and inflammatory genes show no dose-response in irradiated skin",
                 x=0.01, ha="left", fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(FIG / "fig4_vitamind_dose_response.png", dpi=170); plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
