# Phase 5 — Molecular Analysis

Generated 2026-10-01 by `scripts/run_phase5_molecular.py` (pipeline `npi-molecular-1.0`).

## Why this dataset

**GSE86406 — "Oral vitamin D for the attenuation of sunburn"** is the only human
in-vivo dataset found in Phase 1 that links an **orally ingested nutrient** to the UV
response of skin. Twenty healthy adults were randomised to placebo or a single high
dose of vitamin D3 one hour after irradiation; biopsies were taken from the **3x MED
site at 48 h**, so the design is anchored to the same erythema scale the clinical
synthesis uses. Linked publication: PMID 28576736.

Molecular findings are kept in database schema `mol` and are **never pooled with the
clinical MED evidence**. They provide mechanistic context, not effect estimates.

## Design as parsed

| group | samples |
|---|---|
| irradiated_untreated | 18 |
| irradiated_vitaminD | 14 |
| unirradiated_control | 5 |
| irradiated_placebo | 4 |

> The sample titles are easy to misread. `Skin_SSR_No50KVitD` does **not** mean
> unirradiated — the GEO source field spells it out as *'SSR, no vitamin D given'*.
> Every `SSR` sample is irradiated; the `No` prefix marks the untreated arm of that
> dose cohort. Misreading this would invert the main contrast.

39,417 of 53,617 probes passed the expression
floor (log2 >= 4.0). Genes were assigned by genomic overlap
against UCSC refGene (hg19), the build the platform is annotated on.

## C1 — Does the pipeline recover UV biology?

**Yes, strongly.** 1,960 probes differ at FDR < 0.05 between irradiated and unirradiated skin (36 vs 5 samples), 146 of them by more than two-fold.

| direction | genes |
|---|---|
| **Up** | `SERPINB4` (+4.4), `PI3` (+3.8), `S100A9` (+3.7), `SPRR1B` (+3.4), `S100A8` (+3.2), `LCE3D` (+2.9), `HHAT` (+2.8), `SPRR2B` (+2.8), `WTAPP1` (+2.7), `LCE3E` (+2.6), `KRT6C` (+2.4), `VTRNA2-1` (+2.2), `SPRR2G` (+2.0), `FGFBP1` (+1.9), `C10orf99` (+1.8) |
| **Down** | `POSTN` (-1.7), `CENPP` (-1.6), `CILP` (-1.6), `IL37` (-1.6), `CCDC80` (-1.4), `LAMB4` (-1.4), `MIR1244-4` (-1.4), `COL1A2` (-1.4), `CDHR1` (-1.3), `DKK2` (-1.3) |

This is textbook UV biology: alarmins (`S100A8`/`S100A9`), antimicrobial and
cornified-envelope genes (`PI3`, `SPRR1B`, `SPRR2B`, `LCE3D`, `SERPINB4`) and stress
keratins up; dermal collagen and matrix genes (`COL1A2`, `POSTN`, `CILP`) down.
Recovering it is the control that says the pipeline works before any null result is
interpreted.

### Pathway enrichment

**Up-regulated after UV:**

| pathway | genes on array | hits | expected | odds ratio | p | FDR |
|---|---|---|---|---|---|---|
| Cornified envelope / barrier | 24 | 11 | 1.36 | 14.21 | 2.35e-08 | 0.000 |
| DNA damage and repair | 19 | 8 | 1.08 | 12.18 | 4.51e-06 | 0.000 |
| COX / prostaglandin | 21 | 4 | 1.19 | 3.92 | 2.85e-02 | 0.085 |
| NF-kB signalling | 13 | 3 | 0.74 | 5.0 | 3.40e-02 | 0.085 |
| Oxidative stress response | 15 | 3 | 0.85 | 4.16 | 4.97e-02 | 0.099 |
| Lipid metabolism | 17 | 2 | 0.96 | 2.22 | 2.51e-01 | 0.418 |

**Down-regulated after UV:**

| pathway | genes on array | hits | expected | odds ratio | p | FDR |
|---|---|---|---|---|---|---|
| Dermal extracellular matrix | 16 | 6 | 0.45 | 20.9 | 3.08e-06 | 0.000 |
| COX / prostaglandin | 21 | 2 | 0.59 | 3.64 | 1.17e-01 | 0.587 |
| Vitamin D signalling | 9 | 1 | 0.25 | 4.31 | 2.27e-01 | 0.622 |
| Melanogenesis / pigmentation | 10 | 1 | 0.28 | 3.83 | 2.49e-01 | 0.622 |

> These are hand-curated gene sets (`src/molecular/pathways.py`), not MSigDB or GO.
> They answer *'is this named mechanism moving?'*, not *'what is the top pathway
> genome-wide?'*. A full GO/KEGG screen has not been run.

## C2 — Does oral vitamin D change the UV response? (H5)

**No detectable effect.** Of 39,417 probes tested, **0 reach FDR < 0.05** comparing 14 vitamin-D-treated with 22 untreated irradiated samples. The smallest adjusted p-value is 0.38.

**C3 dose-response** across 0 / 50,000 / 100,000 / 200,000 IU is also null: 0 probes at FDR < 0.05, smallest adjusted p-value 0.09.

### The positive control fails

| gene | C1 UV log2FC | C1 FDR | C2 vitamin D log2FC | C2 FDR |
|---|---|---|---|---|
| `CYP24A1` | +0.42 | 0.152 | +0.24 | 0.609 |
| `VDR` | -0.02 | 0.953 | -0.04 | 0.887 |
| `TNF` | -0.04 | 0.839 | +0.08 | 0.770 |
| `NOS2` | +0.00 | 0.994 | +0.09 | 0.817 |
| `PTGS2` | +0.80 | 0.027 | +0.58 | 0.676 |
| `CDKN1A` | +0.61 | 0.020 | +0.18 | 0.708 |

`CYP24A1` is the most reliably vitamin-D-inducible gene in the genome — it is the
canonical readout that circulating vitamin D has reached a tissue and engaged its
receptor. Here it moves **+0.24 log2 (FDR 0.61)**: no induction. `VDR` itself is
flat. Whatever a single oral dose of up to 200,000 IU did in this trial, it did not
produce a detectable transcriptional vitamin D response in skin at 48 hours.

The trial's own reported findings — reduced `TNF` and `NOS2` (iNOS) — are **not
reproduced** in the array data: both are flat, and `TNF` moves slightly in the
opposite direction to the published claim.

### How to read that disagreement

Fairly, and in both directions:

* The published TNF and iNOS results came from **targeted immunohistochemistry and
  protein assays**, which can detect changes a whole-transcriptome array cannot, and
  which measure protein rather than mRNA. The two methods are not interchangeable.
* This analysis uses **Welch t-tests with BH correction**, which is more conservative
  and less powerful than the empirical-Bayes moderated tests (limma) standard in this
  field. A real but modest effect could be missed.
* Group sizes are small (14 vs 22) and there is a single 48-hour timepoint.
* **But** the failure of `CYP24A1` is harder to explain away. It is not a subtle
  inflammatory endpoint; it is the direct transcriptional consequence of vitamin D
  receptor engagement, and it is absent.

**Conclusion for H5:** in the one human dataset that can address it, an oral
nutritional intervention produced a clear *clinical* claim in the source paper but
**no detectable transcriptome-wide signature**, while UV itself produced an
overwhelming one. That asymmetry is the finding.

## How this relates to the clinical synthesis

Phase 4 found no reliable controlled effect of oral nutrients on MED, with a design
gradient suggesting the apparent effects shrink as studies improve. Phase 5 is
consistent with that and adds a mechanistic layer: the UV response itself is large,
reproducible and includes exactly the pathways the clinical literature invokes —
`PTGS2` (COX-2, +0.80, FDR 0.027) and `CDKN1A` (p21, +0.61, FDR 0.020), the
prostaglandin and DNA-damage arms that Rhodes 2003 and the eicosanoid papers measured
directly. The pathways are real. What is missing is evidence that oral nutrients move
them.

This does **not** show nutrients are inert. `kendall_2019` found lipid-mediator
changes without an erythema change, so nutrient effects can exist below the threshold
of both erythema and a 41-sample array.

## Limitations

* One dataset, one nutrient (vitamin D), one timepoint, n=41.
* Welch t-test rather than limma/eBayes; conservative, and stated as such.
* Probe-to-gene assignment by genomic overlap covers 33,583 of 53,981 probes on the platform; genes whose probes lack
  coordinates (for example `IL6`) cannot be assessed at all.
* Curated pathway sets, not an unbiased genome-wide GO/KEGG screen.
* This report analyses GSE86406 alone. The UV signature is replicated against `GSE22083` and `GSE45493` in [`PHASE5b_replication.md`](PHASE5b_replication.md) (6 contrasts); other registered series in `mol.datasets` remain unanalysed.

