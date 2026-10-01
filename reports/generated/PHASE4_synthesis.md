# Phase 4 — Stratified Descriptive Synthesis

Generated 2026-10-01 by `scripts/run_phase4_synthesis.py` (pipeline `npi-effects-1.0`). Every figure is computed from the database.

## Why this is not a pooled meta-analysis

Phase 3 established that only three trials in the database support a between-arm
effect size. Pooling the remainder — uncontrolled before/after changes — would blend
regression to the mean, seasonal variation and repeated-phototest adaptation with any
genuine nutrient effect, and would then present that mixture as a treatment effect
with a confidence interval attached. The evidence does not support that, so it is not
done here.

## 1. Controlled between-arm effects — the entire set

| trial | set | n | active ingredients | Hedges' g (95% CI) | MED ratio | CI excludes 0 | used an approximated SD |
|---|---|---|---|---|---|---|---|
| greentea_2015 | antioxidant | 25 v 25 | 2 | +1.33 (+0.72 to +1.93) | 1.40 | yes | yes |
| almond_2021 | antioxidant | 18 v 21 | 1 | +1.02 (+0.36 to +1.68) | 1.16 | yes | no |
| pomegranate_2019 | antioxidant | 25 v 25 | 1 | +0.71 (+0.15 to +1.28) | 1.17 | yes | no |
| astaxanthin_2018 | antioxidant | 12 v 11 | 1 | +0.58 (-0.23 to +1.39) | 1.10 | no | no |
| redorange_2025 | antioxidant | 27 v 25 | 6 | +0.51 (-0.04 to +1.05) | 1.14 | no | no |
| pomegranate_2019 | antioxidant | 24 v 25 | 1 | +0.49 (-0.07 to +1.05) | 1.14 | no | no |

### Disagreements with the original papers

* **greentea_2015** — recomputed CI excludes zero although the paper reported the comparison as non-significant.
  Paper's own statement: *"active vs placebo, non-significant"*.
* **pomegranate_2019** — recomputed between-arm CI includes zero although the paper reported a positive result (the paper's claim is a within-arm change, not a between-arm difference).
  Paper's own statement: *"vs placebo, p=0.038 on baseline-to-final difference"*.

Where a recomputed estimate disagrees with the source publication, **the source
publication's own analysis takes precedence**. These recomputations rest on
summary statistics and, in one case, on converting a median and interquartile
range into a mean and SD — an approximation that assumes a normal distribution.
For `greentea_2015` that assumption is visibly wrong: the reported upper quartile
equals the median (both 28 mJ/cm²), so the distribution is clumped at the scale
maximum and the derived SD is far too small. The trial's own nonparametric test
found no difference. **The apparent significance is an artefact of the
conversion, not a finding.**

### Shared comparator arms

| trial / comparator | active arms compared against it |
|---|---|
| pomegranate_2019 / placebo | `pom_extract`, `pom_juice` |

Each of these comparisons is against the **same control participants**, so the estimates are correlated and the control arm's n is counted once per comparison. Nothing here pools them, so no summary estimate is biased, but the effect count below is not a count of independent experiments.

### Sensitivity: dropping every approximation-dependent estimate

5 of 6 controlled effects survive.

| trial | Hedges' g (95% CI) | CI excludes 0 |
|---|---|---|
| almond_2021 | +1.02 (+0.36 to +1.68) | yes |
| astaxanthin_2018 | +0.58 (-0.23 to +1.39) | no |
| pomegranate_2019 | +0.71 (+0.15 to +1.28) | yes |
| pomegranate_2019 | +0.49 (-0.07 to +1.05) | no |
| redorange_2025 | +0.51 (-0.04 to +1.05) | no |

**2 of 5 approximation-free controlled effects have a confidence interval excluding zero**: `almond_2021` (+1.02), `pomegranate_2019` (+0.71).

All 6 controlled estimates point in the same direction (higher MED on the active arm), but most are imprecise, and the two that reach conventional significance each carry a specific design caveat recorded in section 2.1.

### 2.1 Design caveats attaching to the significant effects

* **`almond_2021`** — the almond arm contained more Fitzpatrick type IV participants
  than the comparator, a baseline imbalance the authors themselves note. Skin type is
  the strongest known determinant of MED, so an imbalance in it is not a minor issue.
* **`pomegranate_2019`** — randomised and parallel but **open label**. For a visually
  scored threshold this matters. The between-group difference is also driven partly by
  the placebo arm's MED *falling* over the study (384.2 to 367.2 mJ/cm²) rather than by
  the active arms rising, which is itself a reason to distrust the phototest as a
  stable measurement over 12 weeks.
* **`greentea_2015`** — excluded above as a conversion artefact.

## 2. Uncontrolled within-arm changes — descriptive only

These carry no confidence intervals. The variance of a paired change requires the
pre/post correlation, which no trial in this dataset reports.

| trial | arm | role | active ingredients | MED change |
|---|---|---|---|---|
| rhodes_1994 | fish_oil_10g | single_arm_baseline | 2 | +117.5% |
| rhodes_1995 | fish_oil | single_arm_baseline | 2 | +70.7% |
| rhodes_2003 | epa_4g | active_intervention | 1 | +36.1% |
| polypodium_2013 | ple | single_arm_baseline | 1 | +29.8% |
| redorange_2025 | ip | active_intervention | 6 | +23.7% |
| melon_2018 | supplement | active_intervention | 1 | +17.8% |
| almond_2021 | almond | active_intervention | 1 | +17.3% |
| astaxanthin_2018 | astaxanthin | active_intervention | 1 | +13.3% |
| pomegranate_2019 | pom_juice | active_intervention | 1 | +9.0% |
| pomegranate_2019 | pom_extract | active_intervention | 1 | +8.3% |
| redorange_2025 | placebo | placebo_control | 0 | +2.3% |
| almond_2021 | pretzel | active_comparator | 1 | +1.4% |
| greentea_2015 | gtc | active_intervention | 2 | +0.0% |
| pomegranate_2019 | placebo | placebo_control | 0 | -4.4% |
| greentea_2015 | placebo | placebo_control | 0 | -28.6% |

## 3. Stratification by design

| design stratum | arms | median MED change | range |
|---|---|---|---|
| single-arm / uncontrolled | 3 | +70.7% | +29.8% to +117.5% |
| active arm of a controlled trial | 8 | +15.3% | +0.0% to +36.1% |
| control arm of a controlled trial | 4 | -1.5% | -28.6% to +2.3% |

**The apparent benefit shrinks as the design improves.** Single-arm before/after
studies report the largest MED increases; the active arms of controlled trials
report far smaller ones; and control arms move too, in both directions. A design in
which the comparator also changes substantially is a design in which a before/after
difference cannot be read as a treatment effect.

## 4. Stratification by nutrient set and ingredient count

| nutrient set | arms | median MED change | range |
|---|---|---|---|
| antioxidant | 9 | +13.3% | +0.0% to +29.8% |
| fatty_acid | 3 | +70.7% | +36.1% to +117.5% |

| intervention | arms | median MED change |
|---|---|---|
| single active ingredient | 8 | +15.3% |
| multiple active ingredients | 4 | +47.2% |

> **This table must not be read as "fatty acids outperform antioxidants".** The
> comparison is completely confounded with design: every fatty-acid arm here comes
> from an uncontrolled before/after study, and every antioxidant arm comes from a
> controlled trial. The fatty-acid row is higher because those studies had no
> comparator, not because the nutrient did more. With design and nutrient perfectly
> collinear across only seven arms, the two cannot be separated in this dataset.

Ingredient count does not separate the results the way design does. The largest
single value in the dataset (`rhodes_1994`, +117.5%) comes from a two-component fish
oil in an uncontrolled design; the smallest come from well-controlled single- and
multi-component trials alike. **Design, not composition, is what tracks effect size
here.**

## 5. Publication bias

Not assessed. Funnel plots and Egger's test require roughly ten independent
estimates; three are available. Reporting either would give a spurious impression of
having checked. The design gradient in section 3 is the relevant warning, and it
points the same way small-study bias would.

## 6. What this synthesis supports

**The evidence is mixed, directionally consistent, and mostly imprecise. It does not
support a confident claim in either direction.**

More precisely:

* 6 controlled between-arm comparisons are computable, from 5 trials. All point the same way (higher MED on the active arm).
* 2 of 5 approximation-free estimates reach conventional significance, and each has a specific design caveat: a baseline skin-type imbalance in
  `almond_2021`, and open-label assessment plus a falling placebo arm in
  `pomegranate_2019`.
* Effect sizes are modest (Hedges' g roughly 0.5 to 1.0) with wide intervals; the
  largest is a conversion artefact, not a result.
* The design gradient in section 3 remains: uncontrolled studies report far larger
  changes than controlled ones, and control arms move substantially in both
  directions. Any before/after figure from this literature should be discounted
  heavily.
* For omega-3 specifically, **no controlled between-arm effect can be computed at
  all**. Full text for `kendall_2019` was retrieved and confirms the erythema result
  is reported only qualitatively as null.
* For dietary linoleic acid there is **no human trial evidence whatsoever**.

### How this changed when more data arrived

An earlier version of this synthesis, run on three controlled effects, concluded that
every approximation-free estimate spanned zero. Extracting four further trials from
newly located open-access full text overturned that: two controlled effects now
exclude zero. The conclusion was wrong because the evidence base was small, not
because the analysis was. That is a warning about how little it takes to move a
conclusion drawn from six comparisons, and an argument for finishing the extraction
before treating any of this as settled.

### What would change it again

* The remaining unextracted candidates, including free-to-read trials not in PMC.
* Full text for `rhodes_2003`, the only fatty-acid trial with a concurrent comparator.
* Blinded replication of `pomegranate_2019` and a skin-type-balanced `almond_2021`.

### What this does not say

* It does not establish that these nutrients meaningfully protect skin. Two modest,
  caveated signals in a set of six comparisons is weak evidence, and the design
  gradient suggests the true effects are smaller than the literature's headline
  numbers.
* It says nothing about outcomes other than erythema. Phase 3 recorded real changes in
  lipid mediators, p53 expression and immune endpoints; `kendall_2019` found exactly
  that pattern — molecular change without an erythema change.
* **Erythema is not the same as harm.** `rhodes_1994` reported increased epidermal
  lipid peroxidation alongside its raised MED. A higher sunburn threshold does not
  establish reduced DNA damage or reduced cancer risk, and nothing here supports
  treating diet as a substitute for established UV protection.

