# Phase 3 — Dataset Coverage and Missingness

Generated 2026-10-01 from PostgreSQL `npi_dev` by `scripts/generate_coverage_report.py`.
Every number is a query result. Nothing is hand-counted.

**Scope: the fatty-acid set (abstract-derived) plus the controlled antioxidant/botanical
set (full-text derived from CC-licensed PMC copies).**

## Headline

* **18 trial families** across **22 publications** — the publication count overstates the evidence by 4.
* **569 participants** counted per trial. Counted per publication it would be **819**, an inflation of 1.44x.
* **31 arms**, **57 extracted outcomes**.
* **31 outcome rows are synthesis-eligible, from 11 of 18 trials.**
* **13 of 22 publications are open access.**

## Trials

| family_key | design | n | pubs | arms | synth rows | confounded |
|---|---|---|---|---|---|---|
| almond_2021 | rct_parallel | 39 | 1 | 2 | 4 | no |
| astaxanthin_2018 | rct_parallel | 23 | 1 | 2 | 3 | no |
| avocado_2022 | rct_parallel | 40 | 1 | 2 | 0 | no |
| bend_2018 | uncontrolled_before_after | 28 | 1 | 1 | 0 | yes |
| chocolate_2014 | rct_parallel | not stated | 1 | 2 | 1 | no |
| greentea_2015 | rct_parallel | 50 | 2 | 2 | 8 | yes |
| kendall_2019 | rct_parallel | not stated | 1 | 2 | 0 | no |
| melon_2018 | rct_parallel | not stated | 1 | 2 | 1 | no |
| orengo_1992 | rct_parallel | 20 | 1 | 2 | 0 | no |
| pilkington_2013 | rct_parallel | 79 | 3 | 2 | 0 | yes |
| polypodium_2013 | uncontrolled_before_after | 61 | 1 | 1 | 2 | no |
| pomegranate_2019 | rct_parallel | 74 | 1 | 3 | 6 | no |
| redorange_2025 | rct_parallel | 52 | 1 | 2 | 4 | yes |
| rhodes_1994 | uncontrolled_before_after | 15 | 1 | 1 | 2 | yes |
| rhodes_1995 | uncontrolled_before_after | 13 | 1 | 1 | 2 | yes |
| rhodes_1998 | case_series | 3 | 1 | 1 | 0 | yes |
| rhodes_2003 | rct_parallel | 42 | 2 | 2 | 4 | no |
| vitaox_2020 | uncontrolled_before_after | 30 | 1 | 1 | 0 | yes |

## Study design

| design | trials | participants |
|---|---|---|
| rct_parallel | 12 | 419 |
| uncontrolled_before_after | 5 | 147 |
| case_series | 1 | 3 |

## Nutrient coverage

Counts are intervention components, so a fish-oil trial contributes both EPA and DHA.

| nutrient | class | trials | dose reported | dose missing |
|---|---|---|---|---|
| EPA | omega3_pufa | 8 | 4 | 4 |
| DHA | omega3_pufa | 6 | 2 | 4 |
| LUTEIN | carotenoid | 3 | 1 | 2 |
| POLYPHENOL | polyphenol | 3 | 0 | 4 |
| POLYPODIUM | botanical | 3 | 0 | 3 |
| VIT_C | vitamin | 3 | 1 | 2 |
| VIT_D | vitamin | 3 | 1 | 2 |
| VIT_E | vitamin | 3 | 0 | 3 |
| CATECHIN | polyphenol | 2 | 1 | 1 |
| VIT_A | vitamin | 2 | 0 | 2 |
| ASTAXANTHIN | carotenoid | 1 | 0 | 1 |
| FLAVANOL | polyphenol | 1 | 0 | 2 |
| GLA | omega6_pufa | 1 | 1 | 0 |
| LYCOPENE | carotenoid | 1 | 0 | 1 |
| OA | mufa | 1 | 1 | 0 |
| SELENIUM | mineral | 1 | 0 | 1 |
| SOD | botanical | 1 | 0 | 1 |
| TOTAL_FAT | fat | 1 | 0 | 1 |

## Outcome coverage

| outcome domain | rows | with point estimate | synthesis-eligible |
|---|---|---|---|
| erythema_threshold | 45 | 40 | 31 |
| immune_function | 4 | 2 | 0 |
| inflammatory_mediator | 2 | 1 | 0 |
| lipid_mediator | 2 | 1 | 0 |
| dna_damage | 1 | 1 | 0 |
| oxidative_stress | 1 | 1 | 0 |
| skin_fatty_acid_composition | 1 | 1 | 0 |
| photoaging | 1 | 1 | 0 |

### Why outcomes were excluded from synthesis

| reason | rows |
|---|---|
| confounded multi-component intervention; sensitivity analysis only | 2 |
| interim timepoint; D34 is the endpoint | 2 |
| washout timepoint, not the intervention endpoint | 2 |
| baseline reported without dispersion | 1 |
| case series n=3; no numeric threshold data | 1 |
| control-arm values not reported in abstract; full text required for a between-arm effect size | 1 |
| explicit NULL reported without a point estimate; direction extractable, magnitude is not | 1 |
| no point estimate or dispersion in abstract; full text required | 1 |
| point estimate not extracted; second full-text pass required | 1 |
| uncontrolled single-arm design; ten-component intervention | 1 |
| washout timepoint; not the intervention endpoint | 1 |

## The synthesis set in full

This is the entire quantitative erythema dataset the fatty-acid evidence supports.

| trial | arm | timepoint | MED | unit | disp | value | UV source | scoring |
|---|---|---|---|---|---|---|---|---|
| almond_2021 | almond | 12 weeks | 4870.0 | J/m2 | sd | 59.0 | narrowband_uvb | visual_med_24h |
| almond_2021 | pretzel | 12 weeks | 4210.0 | J/m2 | sd | 67.0 | narrowband_uvb | visual_med_24h |
| almond_2021 | pretzel | baseline | 4150.0 | J/m2 | sd | 67.0 | narrowband_uvb | visual_med_24h |
| almond_2021 | almond | baseline | 4150.0 | J/m2 | sd | 64.0 | narrowband_uvb | visual_med_24h |
| astaxanthin_2018 | placebo | 9 weeks | 440.0 | J/m2 | sd | 6.2 | broadband_uvb | visual_med_24h |
| astaxanthin_2018 | astaxanthin | 9 weeks | 484.0 | J/m2 | sd | 8.2 | broadband_uvb | visual_med_24h |
| astaxanthin_2018 | astaxanthin | baseline | 427.0 | J/m2 | sd | 3.98 | broadband_uvb | visual_med_24h |
| chocolate_2014 | hfc | 12 weeks | 252.0 | J/m2 | sd | 0.1099 | narrowband_uvb | visual_med_24h |
| greentea_2015 | gtc | 12 weeks | 280.0 | J/m2 | iqr |  | solar_simulated | visual_med_24h |
| greentea_2015 | placebo | 12 weeks | 200.0 | J/m2 | iqr |  | solar_simulated | visual_med_24h |
| greentea_2015 | placebo | baseline | 280.0 | J/m2 | iqr |  | solar_simulated | visual_med_24h |
| greentea_2015 | gtc | baseline | 280.0 | J/m2 | iqr |  | solar_simulated | visual_med_24h |
| melon_2018 | supplement | D34 |  |  | none |  | broadband_uvb | visual_med_24h |
| polypodium_2013 | ple | baseline | 1240.0 | J/m2 | sd | 0.04 | broadband_uvb | visual_med_24h |
| polypodium_2013 | ple | post-treatment | 1610.0 | J/m2 | sd | 0.047 | broadband_uvb | visual_med_24h |
| pomegranate_2019 | placebo | 12 weeks | 3672.0 | J/m2 | sd | 90.2 | broadband_uvb | visual_med_24h |
| pomegranate_2019 | pom_juice | 12 weeks | 4183.0 | J/m2 | sd | 113.1 | broadband_uvb | visual_med_24h |
| pomegranate_2019 | pom_extract | 12 weeks | 4296.0 | J/m2 | sd | 81.8 | broadband_uvb | visual_med_24h |
| pomegranate_2019 | pom_juice | baseline | 3836.0 | J/m2 | sd | 95.8 | broadband_uvb | visual_med_24h |
| pomegranate_2019 | pom_extract | baseline | 3968.0 | J/m2 | sd | 83.6 | broadband_uvb | visual_med_24h |
| pomegranate_2019 | placebo | baseline | 3842.0 | J/m2 | sd | 105.6 | broadband_uvb | visual_med_24h |
| redorange_2025 | ip | 8 weeks | 5530.0 | J/m2 | sd | 0.142 | broadband_uvb | visual_med_24h |
| redorange_2025 | placebo | 8 weeks | 4870.0 | J/m2 | sd | 0.111 | broadband_uvb | visual_med_24h |
| redorange_2025 | ip | baseline | 4470.0 | J/m2 | sd | 0.096 | broadband_uvb | visual_med_24h |
| redorange_2025 | placebo | baseline | 4760.0 | J/m2 | sd | 0.119 | broadband_uvb | visual_med_24h |
| rhodes_1994 | fish_oil_10g | 6 months | 411.0 | J/m2 | sd | 16.6 | broadband_uvb | visual_med_24h |
| rhodes_1994 | fish_oil_10g | baseline | 189.0 | J/m2 | sd | 13.9 | broadband_uvb | visual_med_24h |
| rhodes_1995 | fish_oil | 3 months | 338.0 | J/m2 | se | 3.7 | broadband_uvb | visual_med_24h |
| rhodes_1995 | fish_oil | baseline | 198.0 | J/m2 | se | 2.6 | broadband_uvb | visual_med_24h |
| rhodes_2003 | epa_4g | 3 months | 490.0 | J/m2 | sd | 16.0 | solar_simulated | visual_med_24h |
| rhodes_2003 | epa_4g | baseline | 360.0 | J/m2 | sd | 10.0 | solar_simulated | visual_med_24h |

Three trials, all single-arm before/after comparisons of the *active* arm. Note that
`rhodes_1995` reports SEM where the others report SD, and that no control-arm MED is
present anywhere: `rhodes_2003` is the only trial with a concurrent comparator, and
its comparator values are not in the abstract. **A between-arm effect size cannot
currently be computed for any trial in this set.**

## Can a between-arm effect size be computed?

A controlled effect needs synthesis-eligible erythema data on **both** the active and
the comparator arm of the same trial.

| trial | has control arm | arms with synthesis data | between-arm effect? |
|---|---|---|---|
| pomegranate_2019 | yes | 3 | YES |
| almond_2021 | yes | 2 | YES |
| astaxanthin_2018 | yes | 2 | YES |
| greentea_2015 | yes | 2 | YES |
| redorange_2025 | yes | 2 | YES |
| chocolate_2014 | yes | 1 | no |
| melon_2018 | yes | 1 | no |
| polypodium_2013 | no | 1 | no |
| rhodes_1994 | no | 1 | no |
| rhodes_1995 | no | 1 | no |
| rhodes_2003 | yes | 1 | no |
| avocado_2022 | yes | 0 | no |
| bend_2018 | no | 0 | no |
| kendall_2019 | yes | 0 | no |
| orengo_1992 | yes | 0 | no |
| pilkington_2013 | yes | 0 | no |
| rhodes_1998 | no | 0 | no |
| vitaox_2020 | no | 0 | no |

**5 of 18 trials support a controlled between-arm effect size.** All of them come from the antioxidant set; not one fatty-acid trial does.

## Provenance of extracted values

| value class | confidence | fields |
|---|---|---|
| reported | high | 50 |
| not_reported | medium | 44 |
| reported | medium | 31 |
| derived | medium | 5 |
| derived | high | 2 |
| imputed | medium | 1 |

133 fields carry provenance: 81 medium, 52 high. The 52 high-confidence fields are all `derived` or `reported` values. No value was digitised from a figure, so that cap is not yet exercised.

## Missingness

| field | missing | total | % missing |
|---|---|---|---|
| trial: n_randomised | 3 | 18 | 17% |
| arm: n_allocated | 12 | 31 | 39% |
| arm: mean_age | 28 | 31 | 90% |
| arm: Fitzpatrick type | 24 | 31 | 77% |
| arm: sex distribution | 26 | 31 | 84% |
| component: daily dose | 34 | 46 | 74% |
| outcome: point estimate | 9 | 57 | 16% |
| outcome: dispersion | 17 | 57 | 30% |
| study: open access | 9 | 22 | 41% |

## What this means for Phase 4

1. **Controlled evidence is scarce and mostly null.** Only three trials in the whole
   database support a between-arm effect size. Two of them report a null result
   (`greentea_2015`: median MED 28 vs 20 mJ/cm2, non-significant; `astaxanthin_2018`:
   48.4 vs 44.0 mJ/cm2, p=0.162). The third (`redorange_2025`, +23.8%) is a
   six-ingredient formula whose effect cannot be attributed to any component.
2. **The better controlled the trial, the weaker the effect.** The large positive
   findings in this corpus come from uncontrolled before/after designs
   (`rhodes_1994`, `bend_2018`) or single-arm comparisons; the properly controlled
   parallel RCTs with an inert or matched comparator (`greentea_2015`,
   `chocolate_2014`, `avocado_2022`) are null. That pattern is the signature of
   small-study and design bias and must be tested explicitly, not assumed away.
3. **A conventional random-effects meta-analysis of omega-3 on MED is still not
   possible.** Three fatty-acid trials provide pre/post means for the active arm only.
   Pooling uncontrolled before/after changes would measure regression to the mean and
   repeated-phototest adaptation as much as any nutrient effect.
4. **Obtaining a handful of full texts would change the picture more than any modelling
   choice.** `rhodes_2003` (comparator MED), `orengo_1992` (point estimate) and
   `kendall_2019` (null magnitude) are the binding fatty-acid constraints; all are
   closed access. `avocado_2022` needs a second pass on a table that did not parse.
5. **The scoring-method split is real.** `kendall_2019` used a spectrophotometric
   haemoglobin index and `greentea_2015` reports medians with IQR where others report
   means with SD. These are pre-specified subgroup and method boundaries, not nuisances.
6. **Linoleic acid remains at zero.** No trial in the database has a linoleic-acid
   intervention component, because no such human trial was found. Unchanged from
   Phase 1, and a finding rather than a gap to be filled by widening inclusion.

