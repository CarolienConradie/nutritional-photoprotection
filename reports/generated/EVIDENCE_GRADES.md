# Evidence Grades

Generated 2026-12-17 by `scripts/generate_evidence_grades.py`.
Criteria: [`docs/evidence_grading.md`](../../docs/evidence_grading.md). Every figure
cited below is a query result, so a grade cannot drift from its evidence.

| Question | Grade |
|---|---|
| Does UV produce a reproducible transcriptional response in human skin? | **Strong** |
| Does reported MED gain depend on study design rather than nutrient? | **Moderate** |
| Are clinical-trial nutrient exposures achievable through ordinary food? | **Moderate** |
| Do oral antioxidant / botanical interventions increase MED? | **Limited** |
| Does omega-3 supplementation increase MED? | **Very limited** |
| Do oral nutrients alter the UV molecular response even without an erythema change? (H5) | **Conflicting** |
| Is dietary linoleic acid associated with UV sensitivity? | **Insufficient evidence** |
| Does the omega-6:omega-3 ratio affect UV tolerance? | **Insufficient evidence** |

## Does UV produce a reproducible transcriptional response in human skin?

**Strong**

*Basis.* 1,960 probes at FDR<0.05 in GSE86406, replicating in 3 independent contrasts across two further cohorts and platforms, with sunscreen and sub-erythemal controls at chance.

*Downgraded for.* None material for this question. Note it is a mechanistic claim, not a clinical one.

## Does reported MED gain depend on study design rather than nutrient?

**Moderate**

*Basis.* Median MED change falls monotonically across design strata (+70.7% uncontrolled, +15.3% controlled active arms, -1.5% control arms) and was independently rediscovered by a regressor in Phase 6.

*Downgraded for.* Few arms per stratum; design is confounded with nutrient class and with duration in this corpus, so the gradient is consistent with, but not proof of, small-study bias.

## Are clinical-trial nutrient exposures achievable through ordinary food?

**Moderate**

*Basis.* NHANES 2021-2023 (6,694 with complete day-1 recalls): median EPA+DHA intake 0.012 g/day, 95th percentile 0.336 g/day, against trial doses of 1.4-4.0 g/day of EPA+DHA.

*Downgraded for.* Single-day dietary recall underestimates habitual intake of episodically consumed foods such as oily fish.

## Do oral antioxidant / botanical interventions increase MED?

**Limited**

*Basis.* 6 controlled between-arm estimates from 5 trials; 2 of 5 approximation-free estimates exclude zero.

*Downgraded for.* Imprecision (most intervals span zero); risk of bias (the two significant results carry a baseline skin-type imbalance and open-label assessment respectively); small-study bias implied by the design gradient.

## Does omega-3 supplementation increase MED?

**Very limited**

*Basis.* 0 controlled between-arm effects are computable for any fatty-acid trial. The evidence is three uncontrolled before/after studies plus one controlled trial whose comparator MED is not reported.

*Downgraded for.* Risk of bias (no concurrent control in the studies with data); indirectness (two used photosensitive patients); the largest reported effect is a confounded multi-ingredient formula.

## Do oral nutrients alter the UV molecular response even without an erythema change? (H5)

**Conflicting**

*Basis.* GSE86406 shows 0 probes changed by oral vitamin D, with its canonical target gene CYP24A1 not induced; the source publication reports reduced TNF and iNOS by targeted assay. Separately, kendall_2019 reports lipid-mediator changes without an erythema change.

*Downgraded for.* One dataset, one nutrient, one timepoint, n=41; conservative Welch tests rather than limma; array and targeted protein assays are not interchangeable.

## Is dietary linoleic acid associated with UV sensitivity?

**Insufficient evidence**

*Basis.* 0 linoleic-acid intervention components exist in the database. A dedicated search returned no human trial manipulating dietary linoleic acid with an erythema outcome.

*Downgraded for.* Not applicable — the trials have not been done. This is not evidence of no effect.

## Does the omega-6:omega-3 ratio affect UV tolerance?

**Insufficient evidence**

*Basis.* No trial reports the ratio in both arms; no trial varies both exposures.

*Downgraded for.* Not applicable — untestable with existing human data.

---

No grade here is a clinical recommendation. Minimal erythema dose is a surrogate
outcome: it is not skin cancer risk, and reduced erythema is not reduced DNA damage —
`rhodes_1994` reported *increased* epidermal lipid peroxidation alongside a raised
threshold. Nothing here supports substituting diet for established UV protection.

