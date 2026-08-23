# Nutritional Photoprotection Intelligence (NPI)

> What does the human evidence actually say about nutrition and resistance to UV-induced skin damage?

**Status: Phases 1–7 complete.**
Start with [`reports/generated/PHASE1_feasibility_report.md`](reports/generated/PHASE1_feasibility_report.md).

## What this project is

An objective assessment of whether dietary fatty-acid composition and antioxidant intake are
associated with human UV resilience, primarily measured as minimal erythema dose (MED). It does
**not** assume that seed oils are harmful, that omega-3 is protective, or that diet can substitute
for established UV protection. Hypotheses H1–H6 are stated so they can be falsified.

---

## Phase 1 — Research discovery

2,111 PubMed records were screened; 70 are core candidates for extraction (human, oral/dietary
exposure, erythema/MED-type outcome, primary study). The evidence is strongly asymmetric:
antioxidants and polyphenols can support a real meta-analysis; omega-3 rests on ~6 reports and
~118 participants from largely one research group, with the most recent controlled study
reporting **no** effect on sunburn threshold; and there is **no human interventional evidence at
all** on dietary linoleic acid and MED. NHANES confirms the trial doses (4–5 g/day EPA) are
~300–400× median habitual intake — pharmacological, not dietary.

| File | Contents |
|---|---|
| `reports/generated/PHASE1_feasibility_report.md` | Full feasibility report (sections A–J) |
| `reports/generated/source_inventory_core.csv` | 70 core candidate studies with PMIDs, DOIs, design, nutrient class |
| `reports/generated/fatty_acid_evidence_table.csv` | Hand-curated fatty-acid evidence, incl. trial-family de-duplication |
| `reports/generated/geo_registry.csv` | 130 human UV-relevant GEO series |
| `reports/generated/prisma_phase1.json` | PRISMA-style counts and exclusion reasons |
| `data/metadata/data_source_registry.json` | Provenance for every external source |

### Data sources (all public, all verified reachable 2026-08-19)

- **PubMed** via NCBI E-utilities — literature discovery
- **NCBI GEO** — human skin UV transcriptomes
- **USDA FoodData Central** — food-level nutrient composition
- **NHANES 2021–2023 (DR1TOT_L)** — population dietary context (downloaded, 19/19 target variables verified)

### Reproducing Phase 1

Requires Python 3.12+ with `pandas`. Scripts hit public APIs; no keys needed.

```bash
python3 scripts/pubmed_search.py
python3 scripts/pubmed_fetch_abstracts.py
python3 scripts/screen_candidates.py
python3 scripts/classify_route.py
python3 scripts/gap_search.py
python3 scripts/consolidate_corpus.py
python3 scripts/profile_core.py
python3 scripts/geo_search.py
python3 scripts/build_phase1_outputs.py
```

---

## Phase 2 — Schema design

The database schema, data dictionary, inclusion/exclusion criteria, extraction contract and
provenance system. Built and verified against a live PostgreSQL instance.

| File | Contents |
|---|---|
| `db/schema.sql` | Canonical DDL — 22 tables, 4 views, 20 enum types, 155 constraints |
| `db/seed_reference.sql` | Nutrient vocabulary, unit-conversion registry, exclusion reasons |
| `db/fixture_phase1_trials.sql` | The two real omega-3 trial families, as a schema exercise |
| `src/extraction/schemas.py` | Pydantic extraction contract; provenance is structurally required |
| `docs/data_dictionary.md` | Generated from the live schema by `scripts/generate_data_dictionary.py` |
| `docs/inclusion_exclusion_criteria.md` | Pre-specified PICOS criteria and exclusion vocabulary |
| `docs/provenance.md` | Field-level provenance, unit normalisation, reported/derived separation |
| `tests/test_schema_integrity.py` | 23 tests asserting the database refuses malformed evidence |
| `tests/test_extraction_schemas.py` | 27 tests asserting the extraction contract catches real errors |

### The central design decision

`trial_families` sits above `studies`, and **arms belong to the trial, not to the publication**.
Each outcome records which publication reported it. Loading the five real Rhodes/Pilkington
papers demonstrates the effect:

```
publications                              5
independent trials                        2
participants summed per PUBLICATION     321   <- the error this prevents
participants per TRIAL                  121   <- correct
```

Two partial unique indexes enforce it: `outcomes_one_synthesis_row_per_arm_measure` stops two
companion papers both entering the synthesis set for the same arm/measure/timepoint, and
`studies_one_primary_per_family` stops a trial having two primary reports. Neither destroys
evidence — a companion paper may still store its value, just not flagged for synthesis.

### Other design decisions

* The outlined wide `fatty_acids` / `antioxidants` tables are replaced by long-format
  `arm_nutrient_exposures` plus `intervention_components`. Both original names survive as
  **views**. The wide shape cannot represent a multi-ingredient supplement, which is exactly
  the confound in PMID 28884844 (EPA+DHA, GLA, lutein, zeaxanthin, vitamin D3).
* `uv_protocols.source_type` and `.erythema_scoring` are **NOT NULL**, and an
  `erythema_threshold` outcome cannot be stored without a protocol. MED under broadband UVB
  scored visually is not the same measurement as a spectrophotometric haemoglobin index.
* `effect_sizes` is a separate table recording `computation_method`, `input_outcome_ids`,
  `assumptions` and `pipeline_version` — droppable and rebuildable from `outcomes`.
* Provenance is **per field**, not per study, with two rules enforced by the database: a
  non-reported value must carry a derivation note, and a value digitised from a figure can
  never be high confidence.
* **MED has no unit-conversion row, deliberately.** It is a person- and lamp-specific
  threshold, not a transferable unit. A test asserts no such row exists. Vitamin E IU→mg is
  stored form-specifically (0.67 natural, 0.45 synthetic) because one factor would be wrong
  for half the literature.
* Risk of bias uses **Cochrane RoB 2** for randomised trials and **ROBINS-I** for the
  uncontrolled before/after studies. No bespoke quality score.

### Setup

```bash
createdb npi_dev
psql -d npi_dev -f db/schema.sql
psql -d npi_dev -f db/seed_reference.sql
psql -d npi_dev -f db/fixture_phase1_trials.sql   # required by tests/test_schema_integrity.py
python3 -m pytest tests -q                        # 100 tests
python3 scripts/generate_data_dictionary.py       # regenerate docs/data_dictionary.md
```

---

## Phase 3 — Ingestion and extraction

The discovery corpus and the fatty-acid evidence set are now in PostgreSQL. PRISMA counts and
coverage statistics are generated by query, not maintained by hand.

| File | Contents |
|---|---|
| `src/ingestion/load_discovery.py` | Loads 2,111 records, 20 queries, 2,111 screening decisions, 130 GEO series |
| `src/ingestion/load_extractions.py` | Validates extraction JSON and loads it with field-level provenance |
| `scripts/author_fatty_acid_extractions.py` | Authors the 8 fatty-acid trial families through the Pydantic models |
| `data/extraction/*.json` | The reviewable extraction artefacts, one per trial family |
| `scripts/generate_prisma.py` | PRISMA flow from the database; asserts it balances |
| `scripts/generate_coverage_report.py` | Coverage and missingness report |
| `reports/generated/PHASE3_coverage_report.md` | **The Phase 3 result** |

### The Phase 3 result

The fatty-acid evidence set, fully extracted:

```
8 trial families / 11 publications / 200 participants
  counted per publication instead:     400  (2.00x inflation avoided)
24 extracted outcomes
  synthesis-eligible:                    6 rows, from 3 of 8 trials
open access:                             2 of 11 publications
```

All six synthesis rows are **single-arm before/after** measurements of the active arm. No
control-arm MED exists anywhere in the set — `rhodes_2003` is the only trial with a concurrent
comparator and its comparator values are not in the abstract. **A between-arm effect size cannot
currently be computed for any omega-3 trial.**

No extracted value is high confidence; all are abstract-derived pending full text.

### Phase 3b — the antioxidant set (full text)

Seven publications were retrieved from PMC under Creative Commons licences and extracted from
full text, adding six trial families. Publisher sites blocked automated retrieval (403) even for
CC-licensed articles; the NCBI PMC API was the workable route. Bronze open access (free to read,
no reuse licence) was deliberately not scraped.

```
14 trial families / 18 publications / 365 participants
  counted per publication instead:     615  (1.68x inflation avoided)
43 extracted outcomes, 19 synthesis-eligible from 8 trials
between-arm effect computable:         3 of 14 trials
```

**Of the three trials where a controlled effect can actually be computed, two are null**
(green tea catechins, astaxanthin) **and the one positive result is a six-ingredient formula.**
A second trial family turned out to be two publications of one trial — the green tea papers
share registration NCT01032031 — which the `trial_families` design caught.

### Running it

```bash
python3 src/ingestion/load_discovery.py
python3 scripts/author_fatty_acid_extractions.py
python3 scripts/author_antioxidant_extractions.py
python3 src/ingestion/load_extractions.py     # idempotent
python3 scripts/generate_prisma.py
python3 scripts/generate_coverage_report.py
```

---

## Phase 4 — Stratified descriptive synthesis

A pooled random-effects meta-analysis is not defensible on this evidence, so it was not run.
See `reports/generated/PHASE4_synthesis.md` for the full reasoning and results.

| File | Contents |
|---|---|
| `src/meta_analysis/effect_sizes.py` | Effect-size formulae; refuses to compute rather than guess |
| `tests/test_effect_sizes.py` | 27 tests checking each formula against a hand-worked example |
| `scripts/run_phase4_synthesis.py` | Computes, stratifies, writes the report and figures |
| `reports/generated/PHASE4_synthesis.md` | **The Phase 4 result** |
| `reports/figures/fig1_controlled_effects.png` | All six controlled between-arm effects |
| `reports/figures/fig2_design_gradient.png` | Effect size vs study design |

### The result

**The evidence is mixed, directionally consistent, and mostly imprecise.** Six controlled
between-arm comparisons are computable, from five trials. All six point the same way (higher MED
on the active arm), but most intervals are wide.

| Trial | Hedges' g (95% CI) | |
|---|---|---|
| greentea_2015 | +1.33 (+0.72 to +1.93) | **artefact** — see below |
| almond_2021 | +1.02 (+0.36 to +1.68) | excludes 0; baseline skin-type imbalance |
| pomegranate_2019 (extract) | +0.71 (+0.15 to +1.28) | excludes 0; open label |
| astaxanthin_2018 | +0.58 (−0.23 to +1.39) | spans 0 |
| redorange_2025 | +0.51 (−0.04 to +1.05) | spans 0; six-ingredient formula |
| pomegranate_2019 (juice) | +0.49 (−0.07 to +1.05) | spans 0 |

Two of five approximation-free effects reach conventional significance, and each carries a
specific design caveat: `almond_2021` had more Fitzpatrick type IV participants in the active
arm (skin type being the strongest known determinant of MED), and `pomegranate_2019` was open
label with a placebo arm whose MED *fell* over the study.

The green tea estimate **contradicts its own paper**, which reported the comparison as
non-significant. The cause is the median/IQR → mean/SD conversion: the reported upper quartile
equals the median (both 28 mJ/cm²), so the distribution is clumped and the derived SD is far too
small. The trial's nonparametric test is correct and this recomputation is not. The synthesis
records the disagreement rather than burying it, and drops the estimate in sensitivity analysis.

### An earlier conclusion that the data overturned

Run on three controlled effects, this synthesis originally concluded that *every*
approximation-free estimate spanned zero. Extracting four further trials from newly located
open-access full text overturned that — two effects now exclude zero. The conclusion was wrong
because the evidence base was small, not because the analysis was. The report's conclusions are
now generated from the data rather than written by hand, so they cannot go stale again.

### The design gradient

| Design stratum | Arms | Median MED change |
|---|---|---|
| Single-arm, uncontrolled | 3 | **+70.7%** |
| Active arm of a controlled trial | 8 | **+15.3%** |
| Control arm of a controlled trial | 4 | **−1.5%** |

The apparent benefit shrinks monotonically as design improves, and control arms move
substantially too. This finding *survived* the addition of new data, unlike the one above.
Design, not nutrient composition, is what tracks effect size in this corpus.

Publication bias was **not** assessed: six estimates cannot support a funnel plot or Egger's
test, and running one would imply a check that had not really been made.

---

## Phase 5 — Molecular analysis

**GSE86406 — "Oral vitamin D for the attenuation of sunburn"** is the only human in-vivo dataset
found in Phase 1 linking an *orally ingested* nutrient to the UV response of skin. Biopsies came
from the **3× MED site at 48 h**, anchoring it to the same erythema scale as the clinical
synthesis. Molecular results live in schema `mol` and are never pooled with the MED evidence.

| File | Contents |
|---|---|
| `src/molecular/geo_matrix.py` | Series-matrix parsing and GSE86406 design decoding |
| `src/molecular/differential.py` | Welch t-test + Benjamini-Hochberg; Spearman dose-response |
| `src/molecular/pathways.py` | Ten hand-curated pathway sets + Fisher enrichment |
| `scripts/run_phase5_molecular.py` | Runs the contrasts, persists to `mol`, writes report and figures |
| `reports/generated/PHASE5_molecular.md` | **The Phase 5 result** |
| `reports/figures/fig3_gse86406_volcano.png` | UV effect vs vitamin D effect, side by side |

### The result

| Contrast | Significant at FDR < 0.05 |
|---|---|
| **C1** UV effect (36 irradiated vs 5 unirradiated) | **1,960 probes** (146 over two-fold) |
| **C2** vitamin D effect (14 treated vs 22 untreated, all irradiated) | **0** |
| **C3** dose-response, 0 / 50k / 100k / 200k IU | **0** (smallest FDR 0.09) |

The UV response is textbook and recovers exactly the mechanisms the clinical literature invokes:
cornified-envelope/barrier genes (OR 14.2), DNA damage and repair (OR 12.2), COX/prostaglandin
and NF-κB up; dermal collagen and matrix down (OR 20.9). `PTGS2` (COX-2) +0.80 and `CDKN1A`
(p21) +0.61 are the same prostaglandin and DNA-damage arms measured directly by Rhodes 2003 and
the eicosanoid papers.

**The vitamin D positive control fails.** `CYP24A1` — the most reliably vitamin-D-inducible gene
in the genome, and the canonical readout that circulating vitamin D has engaged its receptor —
moves +0.24 log2 (FDR 0.61). No induction. `VDR` is flat. The trial's own published findings
(reduced TNF-α and iNOS) are not reproduced in the array data.

That disagreement is reported fairly in both directions: the published results came from
targeted protein assays, which can detect what a whole-transcriptome array cannot, and this
analysis uses conservative Welch tests rather than limma/eBayes. But the absence of `CYP24A1`
induction is harder to explain away than a subtle inflammatory endpoint.

**For H5:** in the one human dataset able to address it, UV produced an overwhelming
transcriptional signature and an oral nutrient produced none. This does *not* show nutrients are
inert — `kendall_2019` found lipid-mediator changes without an erythema change, so effects can
exist below the threshold of both erythema and a 41-sample array.

### Phase 5b — does the UV signature replicate?

A single dataset showing "UV moves a lot, vitamin D moves nothing" is only as good as that
dataset. The UV half is testable against independent cohorts, and holds.

| Dataset | Platform | Contrast | Same direction | ρ |
|---|---|---|---|---|
| GSE45493 | GPL6480 | UVB 30 mJ/cm² vs control | **79.8%** | 0.50 |
| GSE22083 | GPL96 | 1 MED ssR vs unexposed | **75.8%** | 0.48 |
| GSE45493 | GPL6480 | UVA1 vs control | 74.3% | 0.40 |
| GSE22083 | GPL96 | 1 MED ssA (UVB removed) | 59.9% | 0.16 |
| GSE22083 | GPL96 | **1 MED ssR through sunscreen** | **49.2%** | 0.00 |
| GSE22083 | GPL96 | 0.1 MED ssR (sub-erythemal) | 46.2% | −0.02 |

The 726-gene signature reproduces across two independent cohorts on two other platforms
(binomial p = 4×10⁻⁵³), and the specificity controls behave exactly as they should:
**sunscreen abolishes it** (49.2%, chance), and a **sub-erythemal dose produces none of it**
(46.2%). A signature that appears with erythemal UVB, vanishes under sunscreen and vanishes
below the erythema threshold is behaving like UV biology, not a batch effect.

This does not replicate the *vitamin D* null — no second human dataset pairs an oral nutrient
with a UV challenge and a transcriptome. But it does mean the assay demonstrably detects a real
effect in the same tissue while detecting nothing from the nutrient.

---

## Phase 6 — Machine learning: a documented refusal

`reports/generated/PHASE6_ml_feasibility.md`. A random forest **does** beat the mean under
leave-one-study-out validation (R² = 0.52). Ablation shows why that is not a result: the signal
sits in `duration_days` and `is_controlled`, which encode study design, not biology. The two
uncontrolled fish-oil trials ran longest and reported the largest changes, so duration is a
proxy for *which study a row came from*. The model rediscovers the Phase 4 design gradient and
would publish `duration_days` as its top feature — read as "longer supplementation works
better", which the data does not support. Dropping any one of 13 rows moves R² between 0.20 and
0.64. **No predictive model is reported.**

## Phase 7 — API and dashboard (minimal)

A read-only FastAPI service over the evidence database, plus a single-page dashboard. Every
number on the page is a live query, so the dashboard cannot drift from the analysis.

```bash
python3 -m uvicorn api.main:app --port 8137 --reload
# then open http://localhost:8137
```

Endpoints: `/api/overview`, `/api/effects`, `/api/trials`, `/api/design-gradient`,
`/api/molecular`, `/api/nutrients`.

---

## Evidence grades

Every conclusion carries a grade, generated from the database against criteria in
[`docs/evidence_grading.md`](docs/evidence_grading.md) so a grade cannot drift from its
evidence. Full detail: `reports/generated/EVIDENCE_GRADES.md`.

| Question | Grade |
|---|---|
| Does UV produce a reproducible transcriptional response in human skin? | **Strong** |
| Does reported MED gain depend on study design rather than nutrient? | **Moderate** |
| Are clinical-trial nutrient exposures achievable through ordinary food? | **Moderate** |
| Do oral antioxidant / botanical interventions increase MED? | **Limited** |
| Does omega-3 supplementation increase MED? | **Very limited** |
| Do oral nutrients alter the UV molecular response without an erythema change? (H5) | **Conflicting** |
| Is dietary linoleic acid associated with UV sensitivity? | **Insufficient evidence** |
| Does the omega-6:omega-3 ratio affect UV tolerance? | **Insufficient evidence** |

*Insufficient evidence* means the trials have not been done. It is not evidence of no effect.

---

## Disclaimer

This project is an analysis of scientific evidence and is **not medical advice**. Reduced erythema
does not mean absence of UV-induced cellular or DNA damage — one of the studies found here
(PMID 8040603) reported increased epidermal lipid peroxidation alongside a raised MED. Dietary
factors are not substitutes for established UV-protection strategies.
