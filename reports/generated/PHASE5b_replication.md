# Phase 5b — Does the UV signature replicate?

Generated 2026-10-01 by `scripts/run_phase5b_replication.py`.

Phase 5 reported that UV moves 1,960 probes in GSE86406 while oral vitamin D moves
none. The second half of that claim rests on one dataset; the first half can be
checked against independent cohorts on different platforms, and is here.

**Signature:** the 736 genes changed by UV in GSE86406 at
FDR < 0.05 with |log2 fold change| > 0.5.

## Replication

| dataset | platform | contrast | n | shared genes | same direction | Spearman ρ |
|---|---|---|---|---|---|---|
| GSE22083 | GPL96 | 1 MED ssR vs unexposed | 14 v 14 | 500 | 75.8% | 0.527 |
| GSE22083 | GPL96 | 0.1 MED ssR vs unexposed (sub-erythemal) | 14 v 14 | 500 | 44.8% | -0.082 |
| GSE22083 | GPL96 | 1 MED ssR WITH SUNSCREEN vs unexposed | 12 v 14 | 500 | 49.4% | 0.022 |
| GSE22083 | GPL96 | 1 MED ssA (no UVB) vs unexposed | 8 v 14 | 500 | 59.6% | 0.168 |
| GSE45493 | GPL6480 | UVB 30 mJ/cm2 vs control | 10 v 9 | 633 | 80.3% | 0.524 |
| GSE45493 | GPL6480 | UVA1 vs control | 28 v 9 | 633 | 74.7% | 0.417 |

Concordance is the share of signature genes moving the same way in the replication;
50% is chance. Spearman ρ correlates the fold changes themselves.

**The signature replicates.** In `GSE45493: UVB 30 mJ/cm2 vs control`, 80.3% of 633 shared genes move the same way (binomial p = 5.8e-56) with ρ = 0.524. Two independent cohorts, two platforms, different labs and years.

### The UVB-removal controls

| contrast | same direction | Spearman ρ |
|---|---|---|
| 0.1 MED ssR vs unexposed (sub-erythemal) | 44.8% | -0.082 |
| 1 MED ssR WITH SUNSCREEN vs unexposed | 49.4% | 0.022 |
| 1 MED ssA (no UVB) vs unexposed | 59.6% | 0.168 |

GSE22083 included arms where UVB was blocked by sunscreen, absent from the
spectrum (ssA = solar-simulated UVA/visible/infrared), or delivered below the
erythemal threshold. These are the sharpest available test that the concordance
above is not an artefact of biopsy, handling or batch — and they behave exactly
as they should:

* **Sunscreen abolishes it.** The same 1 MED dose through sunscreen gives 49.4% concordance (ρ = 0.022) — indistinguishable from the 50% expected by chance.
* **It is dose-dependent.** A sub-erythemal 0.1 MED exposure gives 44.8% (ρ = -0.082). One tenth of an erythemal dose does not produce a tenth of the signature; it produces none.
* **It is mostly UVB-driven.** Removing UVB from the spectrum leaves 59.6% (ρ = 0.168), well below the full-spectrum arm but above chance, consistent with a partial UVA contribution.

A signature that appears at an erythemal UVB dose, vanishes under sunscreen and
vanishes below the erythema threshold is behaving like UV biology rather than
like a batch effect.

## What this settles, and what it does not

* The UV arm of Phase 5 is **not** a single-dataset artefact. The transcriptional
  response to an erythemal UV dose reproduces across cohorts and platforms.
* That makes the vitamin D null more informative, not less: the assay demonstrably
  detects a real UV effect in the same tissue, and detects nothing from the nutrient.
* It does **not** replicate the vitamin D null itself. No second human dataset exists
  that gives an oral nutrient plus a UV challenge plus a transcriptome; GSE86406
  remains the only one, and that remains the binding limitation of Phase 5.

