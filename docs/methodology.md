# Methodology

How this project moved from a question to a set of graded conclusions, and why each choice was
made. Criteria for inclusion are in [`inclusion_exclusion_criteria.md`](inclusion_exclusion_criteria.md);
provenance rules in [`provenance.md`](provenance.md); grading in [`evidence_grading.md`](evidence_grading.md).

## The pipeline

```mermaid
flowchart TD
  subgraph Discovery
    A[PubMed E-utilities<br/>20 pre-registered queries] --> B[2,111 unique records]
    B --> C[Rule-based triage<br/>evidence terms stored per decision]
    C --> D[70 core candidates]
  end
  subgraph Acquisition
    D --> E[Unpaywall licence check]
    E --> F[PMC EFetch<br/>CC-licensed full text only]
    D --> G[Abstract-derived extraction]
  end
  subgraph Extraction
    F --> H[Pydantic extraction contract<br/>provenance required per value]
    G --> H
    H --> I[(PostgreSQL<br/>lit / mol / ref)]
  end
  subgraph Analysis
    I --> J[Effect sizes<br/>Hedges g, MD, log ROM]
    J --> K[Stratified synthesis]
    I --> L[GEO differential expression]
    L --> M[Pathway enrichment + replication]
  end
  K --> N[Evidence grades]
  M --> N
  N --> O[API + dashboard]
```

## Why a stratified synthesis rather than a pooled meta-analysis

A pooled random-effects estimate requires effect sizes that mean the same thing. Only six
between-arm comparisons in this database are computable at all; the remainder are uncontrolled
before/after changes. Pooling those would blend regression to the mean, seasonal variation and
repeated-phototest adaptation into a single number and present it as a treatment effect with a
confidence interval attached. The evidence does not support that.

What it does support is stratification — by design, by ingredient count, by nutrient class —
and that stratification produced the project's most robust finding: reported MED gain shrinks
monotonically as design improves.

That claim is now tested against removal as well as addition. `scripts/run_phase4_robustness.py`
drops each trial family in turn — by family, never by publication, so a companion paper cannot
leave its own experiment's arms behind — and recomputes the three stratum medians. The ordering
holds in all 10 runs and no run empties a stratum. Two deliberate choices: an ordering over
fewer than three populated strata is reported as *undefined* rather than counted as a survival,
and this is not a leave-one-out meta-analysis, because there is no pooled estimate here to
perturb. The direction is robust; the magnitude is not, and the report says so.

## Effect measures

| Measure | When used |
|---|---|
| **Hedges' g** | Primary. MED is reported in mJ/cm², J/cm² and exposure seconds under different lamps; the raw scales are not comparable across trials. |
| **Mean difference** | Where both arms used the same instrument and unit. Reported alongside g for interpretability. |
| **Log ratio of means** | Scale-free and natural for a threshold. Reported as a MED ratio. |
| **Within-arm percent change** | Descriptive only, and never given a confidence interval — the variance of a paired change needs the pre/post correlation, which no trial in this dataset reports. |

Dispersion conversions (SEM→SD exact, IQR→SD approximate) are recorded as assumptions on every
estimate, so a sensitivity analysis can drop every estimate that depended on one. Doing exactly
that is what revealed the `greentea_2015` artefact.

## Handling disagreement with source publications

Where a recomputation here disagrees with the paper it came from, **the paper's analysis takes
precedence** and the disagreement is reported rather than resolved in this project's favour. Two
occurred:

* `greentea_2015` — recomputed CI excludes zero; the trial reported non-significance. The
  median/IQR→mean/SD conversion assumes normality, and the reported upper quartile equals the
  median, so the distribution is clumped and the derived SD far too small. The trial's
  nonparametric test is correct.
* `pomegranate_2019` — recomputed between-arm CI includes zero; the paper reported a positive
  result. The paper's claim is a within-arm change, which is a different comparison.

## Molecular analysis

Differential expression uses Welch's t-test with Benjamini–Hochberg correction — deliberately
more conservative and less powerful than the empirical-Bayes moderated tests (limma) standard in
this field, which are not available in this environment. The limitation is stated rather than
hidden, and effect sizes accompany every p-value.

Probe-to-gene assignment for GPL16686 is by **genomic overlap against UCSC refGene (hg19)**, the
build the platform is annotated on. An earlier attempt via RefSeq accessions covered only 17.6k
of 54k probes and silently omitted `NOS2`, `VDR` and `CYP24A1` — the single most important gene
for the analysis. Coordinate mapping recovered all three.

Pathway sets are hand-curated and readable (`src/molecular/pathways.py`) rather than MSigDB
downloads. They answer "is this named mechanism moving?", not "what is the top pathway
genome-wide", and are labelled as such wherever used.

## Reproducibility

Every stage is a script, run in order, from an empty database. Raw downloads are not committed
because each is re-fetchable; the derived evidence and all hand-curated extraction is. The
full sequence is in the README, and the end-to-end rebuild is verified.

## What was deliberately not done

* **No pooled meta-analytic estimate.** See above.
* **No publication-bias test.** Funnel plots and Egger's need roughly ten independent estimates;
  six exist.
* **No predictive model.** A random forest reaches R² = 0.52 under leave-one-study-out
  validation, but ablation shows it is predicting study design, not biology. See
  [`../reports/generated/PHASE6_ml_feasibility.md`](../reports/generated/PHASE6_ml_feasibility.md).
* **No subgroup analysis by skin type, age or sex.** Those fields are 83–100% missing.
