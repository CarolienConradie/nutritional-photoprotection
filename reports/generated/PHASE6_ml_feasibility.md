# Phase 6 — Machine Learning: why no model is reported

Generated 2026-08-23 by `scripts/run_phase6_ml_feasibility.py`.

The brief asks for machine learning **only if the dataset is large enough**. It is not,
but the reason turned out to be more interesting than sample size alone, so this
documents what a model actually does with this data rather than asserting it cannot.

## The modelling dataset

* **14 arms** have a paired baseline and endpoint MED,
  across **9 independent trials**.
* **2 arms** have every candidate feature.

| feature | arms with a value | coverage |
|---|---|---|
| `n_components` | 14 | 100% |
| `med_baseline` | 14 | 100% |
| `is_active` | 14 | 100% |
| `is_controlled` | 14 | 100% |
| `duration_days` | 13 | 93% |
| `n_analysed` | 11 | 79% |
| `fitzpatrick_min` | 4 | 29% |
| `mean_age` | 2 | 14% |

The variables that matter most are the ones that are missing. **Skin type** is the
strongest known determinant of the erythema threshold; **age** is next. Both are
recorded for a minority of arms. Restricting to features present in at least 80% of
arms leaves **5** (`duration_days`, `n_components`, `med_baseline`, `is_active`, `is_controlled`) across **13 rows** — about
**2.6 observations per variable**, against a
conventional floor of ten to fifteen.

## The surprise: a model does beat the mean

Rows from one trial are correlated, so validation holds out whole trials
(leave-one-study-out) rather than random rows.

| model | predictions | MAE (pp) | R² |
|---|---|---|---|
| mean baseline | 13 | 29.0 | -0.226 |
| ridge | 13 | 25.1 | 0.249 |
| random forest | 13 | 16.8 | 0.521 |

The random forest reaches **R² = 0.521** where predicting the training mean
scores -0.226. Taken at face value that looks like a working predictive model.
It is not. The next two sections are why.

## What the model is actually using

| feature set | R² (random forest) | MAE |
|---|---|---|
| all viable features | 0.521 | 16.8 |
| without med_baseline | 0.648 | 14.3 |
| without is_active | 0.504 | 17.1 |
| without design flag (is_controlled) | 0.458 | 17.5 |
| duration_days alone | 0.442 | 18.4 |
| is_controlled alone | 0.299 | 19.7 |
| n_components alone | -0.082 | 25.3 |

Removing `med_baseline` and `is_active` **improves** performance, so neither is the
source. The signal sits in `duration_days` and `is_controlled` — and those encode
study design, not biology:

| design | arms | mean MED change |
|---|---|---|
| `rct_parallel` | 11 | +7.1% |
| `uncontrolled_before_after` | 3 | +72.7% |

This is the **design gradient from Phase 4**, rediscovered by a regressor. The two
uncontrolled fish-oil studies ran the longest (3–6 months) and reported the largest
changes; the controlled antioxidant trials mostly ran 84 days and reported small ones.
`duration_days` is therefore a near-perfect proxy for *which study a row came from*.
The model is not predicting how skin responds to a nutrient. It is predicting **how
large a number a study reported, from how weak its design was.**

That makes it a bias detector, and a redundant one — Phase 4 already measured the same
gradient directly and with an interpretable estimate.

## And it is not stable

Dropping any single row from the 13 available moves cross-validated R²
between **-0.099** and **0.595** — a threefold swing from one observation.
No conclusion that moves that much under the removal of one data point should be
reported as a finding.

## Decision

**No predictive model is reported for this project.**

The danger here is specific and worth naming. A random forest on this data yields
feature importances that would rank `duration_days` at the top. Published as a
finding, that reads as *"longer supplementation produces greater photoprotection"* —
a causal claim about nutrition. What the model has actually learned is that older,
uncontrolled studies ran longer and reported bigger numbers. It would be the most
quotable output of the entire project and the least true.

Phases 4 and 5 already answer the scientific questions with methods matched to the
evidence. Declining to add a model is the correct engineering decision, not a gap.

## What would make ML defensible

* Individual participant data rather than arm-level summaries; the hierarchy currently
  stops at the arm, giving tens of rows where a model needs thousands.
* Consistent reporting of skin type, age and sex — which requires the source
  literature to change, not this pipeline.
* Design and duration to be decorrelated, which in this corpus they are not.

