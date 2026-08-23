# Evidence Grading Framework

Every conclusion this project states carries a grade. The grades are defined here, applied in
`scripts/generate_evidence_grades.py`, and the resulting table is generated from the database
rather than written by hand — so a grade cannot drift from the evidence behind it.

## Why not GRADE verbatim

GRADE is designed for clinical guideline development, where the question is whether to
recommend an intervention. This project asks a narrower question — *how much do we actually
know?* — and its evidence base is dominated by small mechanistic trials with a surrogate
outcome. The grades below borrow GRADE's logic (start from design, downgrade for risk of bias,
inconsistency, indirectness, imprecision) without claiming to be a GRADE assessment, which
would imply a formal process this project has not carried out.

Risk of bias at the trial level uses **Cochrane RoB 2** for randomised trials and **ROBINS-I**
for uncontrolled before/after designs, as documented in `docs/inclusion_exclusion_criteria.md`.

## The grades

| Grade | Meaning |
|---|---|
| **Strong** | Multiple controlled trials, consistent direction, precise estimates, low risk of bias, direct outcome. |
| **Moderate** | Controlled evidence exists and is reasonably consistent, but is limited by number, precision, or one serious design concern. |
| **Limited** | Some controlled evidence, but few trials, wide intervals, or serious design caveats on the positive results. |
| **Very limited** | Evidence exists but is uncontrolled, indirect, or confounded such that an effect cannot be attributed. |
| **Conflicting** | Trials of comparable quality point in different directions, or a recomputation disagrees with the source analysis. |
| **Insufficient evidence** | The studies required to answer the question have not been done. Not the same as evidence of no effect. |

## Downgrading criteria

A conclusion starts at the level its best available design supports and is downgraded for:

* **Risk of bias** — no concurrent control; open-label assessment of a visually scored outcome;
  baseline imbalance in a strong determinant of the outcome (skin type).
* **Inconsistency** — trials of similar quality disagreeing, or an internal recomputation
  disagreeing with the published analysis.
* **Indirectness** — photosensitive-patient populations rather than healthy volunteers;
  surrogate outcomes; multi-ingredient interventions from which no single nutrient can be
  isolated.
* **Imprecision** — confidence intervals spanning zero, or fewer than roughly three independent
  controlled estimates.
* **Publication and small-study bias** — not formally testable here (six estimates against the
  ~ten a funnel plot needs), but the design gradient in Phase 4 is treated as evidence that it
  is operating.

## Two rules that override the arithmetic

1. **The source publication's own analysis takes precedence over any recomputation here.**
   Where they disagree — as for `greentea_2015` — the conclusion is graded *Conflicting* and the
   disagreement is reported, not resolved in this project's favour.
2. **"Insufficient evidence" is a finding, not a failure.** Where the trials have not been done,
   that is stated plainly and is never softened into a weak positive by widening inclusion
   criteria.

## What a grade does not mean

No grade here is a clinical recommendation. A surrogate outcome (minimal erythema dose) is not
skin cancer risk, and reduced erythema is not reduced DNA damage — one included trial reported
*increased* epidermal lipid peroxidation alongside a raised threshold. Nothing in this framework
supports substituting diet for established UV protection.
