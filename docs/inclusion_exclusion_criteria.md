# Study Inclusion and Exclusion Criteria

**Status: proposed for review (Phase 2). Not yet applied.**

These criteria are pre-specified before extraction so that inclusion decisions cannot be
tuned to produce a preferred answer. Any change after extraction begins must be recorded as
a dated amendment at the bottom of this file, with its reason.

The unit of inclusion is the **trial family** (one experiment), never the publication.
Phase 1 found five publications describing two trials; including publications would have
inflated the omega-3 evidence base by 2.65× (321 vs 121 participants).

---

## PICOS

### Population
**Include:** human participants of any age, sex or Fitzpatrick phototype.

**Record separately, do not silently pool:** `study_arms.population_type` distinguishes
healthy volunteers from photosensitive patients (polymorphic light eruption, hydroa
vacciniforme), transplant recipients and other dermatological patients. Two of the six
omega-3 MED studies used photosensitive patients. Their inclusion is an **indirectness**
judgement to be made explicitly in the evidence grading, not a screening decision.

**Exclude:** animal studies, and studies in cell lines, reconstructed epidermis or ex-vivo
skin where no in-vivo human arm exists. These may be registered in `mol` as mechanistic
context but never enter the clinical synthesis.

### Intervention / Exposure
**Include:** any **orally ingested** nutritional exposure — isolated supplement, multi-component
supplement, botanical extract, whole food, or whole-diet modification.

**Exclude:** topical application. This is a scope decision, not a judgement about efficacy:
topical antioxidants are a large, separate literature with different pharmacokinetics, and
mixing routes would make the pooled estimate uninterpretable. Phase 1 identified 17 records
excluded on this basis at screening; studies with both an oral and a topical arm are
included, with only the oral arm extracted.

**Flag, do not exclude:** multi-component interventions. `lit.intervention_confounding`
computes `n_active_components` per arm. Interventions with more than one active ingredient
enter **sensitivity analyses only**, because their effect cannot be attributed to a single
nutrient. The reference case is PMID 28884844, whose +84% MED came from a formula combining
EPA+DHA, GLA, lutein, zeaxanthin and vitamin D3.

### Comparator
**Preferred:** concurrent placebo or active comparator arm.

**Include with downgrade:** uncontrolled before/after designs. Excluding them would discard
three of the six omega-3 MED studies and leave the synthesis on two trials, so they are
included and assessed with ROBINS-I, which will correctly rate them at serious risk of bias
for confounding and outcome measurement. A pre-specified sensitivity analysis restricted to
controlled designs is mandatory, not optional.

### Outcomes
**Primary:** minimal erythema dose (MED) or an equivalent erythemal threshold, measured
in vivo after a controlled UV challenge.

**Secondary:** erythema intensity, UV-induced p53 and other DNA-damage markers,
prostaglandins and lipid mediators, inflammatory cytokines, oxidative-stress markers, skin
fatty-acid composition, immune endpoints (contact hypersensitivity, Langerhans cells), and
gene expression.

An outcome cannot be recorded without its UV protocol. `lit.outcomes` refuses to store an
`erythema_threshold` row without a `protocol_id`, and `lit.uv_protocols` requires both
`source_type` and `erythema_scoring`. MED under broadband UVB scored visually at 24 h is not
the same measurement as a spectrophotometric haemoglobin index under solar-simulated
radiation, and the same research group has used both.

### Study design
**Include:** RCTs (parallel and crossover), controlled non-randomised trials, and
uncontrolled before/after studies.

**Include for context only, flagged and analysed separately:** cross-sectional and cohort
studies (e.g. SU.VI.MAX, PMID 23938188). These inform observational context and can never
support a causal claim.

**Exclude:** reviews, editorials, comments, letters, case reports and case series with n < 5.
Reviews and existing meta-analyses are retained in a separate register for **reference
chasing**, which Phase 1 has not yet performed.

### Language and date
No language or date restriction. Non-English records are flagged for translation rather than
excluded; excluding them is a known source of bias. No date limit — the earliest relevant
omega-3 MED trial is from 1992.

---

## Exclusion reason vocabulary

Every exclusion stores a structured `reason_code` from `ref.exclusion_reasons`; the database
refuses to record an exclusion without one (`screening_exclusion_needs_reason`). This is what
makes the PRISMA flow diagram pipeline-generated rather than hand-counted.

### Title/abstract stage
| Code | Meaning |
|---|---|
| `animal_study` | Non-human in-vivo evidence only |
| `cell_only` | In vitro / reconstructed skin only |
| `no_uv_outcome` | No erythema, MED or UV-response endpoint |
| `no_nutritional_exposure` | No dietary or supplement exposure |
| `topical_route` | Applied to skin rather than ingested |
| `review_article` | Review, editorial, comment or letter |
| `duplicate_record` | Same record retrieved more than once |
| `route_unclear` | Cannot determine oral vs topical from abstract |

### Full-text stage
| Code | Meaning |
|---|---|
| `companion_publication` | Same trial already represented; retained for mechanistic outcomes only |
| `insufficient_outcome_data` | No extractable point estimate or dispersion |
| `no_full_text_access` | Paywalled and unobtainable |
| `wrong_population` | Population does not match the review question |
| `confounded_intervention` | Effect not attributable to the nutrient of interest; sensitivity analysis only |

`route_unclear` and `no_full_text_access` are **provisional** states. A record excluded on
either must be revisited if the full text is later obtained. Phase 1 found only 2 of 70 core
candidates are open access, so `no_full_text_access` is expected to be the single largest
full-text exclusion category and must be reported prominently as an access limitation rather
than buried as an exclusion.

---

## Screening procedure

1. **Automated triage** (`screener = 'rule_based_v1'`) assigns a provisional tier and stores
   the matched terms in `screening_decisions.evidence_terms` so every decision is auditable.
2. **Human title/abstract screening** on everything the rules did not confidently exclude.
   Automated exclusion alone is never final for a record that mentions both a nutritional
   exposure and a UV outcome.
3. **Full-text screening** against these criteria, recording the reason code.
4. **Reference chasing** from the 27 identified reviews and from every included trial.

Decisions are stored per `(record_id, stage, screener)`, so a second screener's decisions can
be added later and inter-rater agreement computed without overwriting the first pass.

---

## What these criteria mean for the expected result

Applying them to the Phase 1 corpus is expected to yield a synthesis that is adequate for
antioxidants and inadequate for fatty acids. That asymmetry is the finding, and the criteria
are deliberately written so that it cannot be hidden by loosening inclusion for omega-3 or
tightening it for antioxidants. In particular:

* There is **no criterion under which a linoleic-acid MED synthesis becomes possible**, because
  no such human trial exists. The correct output is "insufficient evidence", not a wider net.
* The omega-3 synthesis will contain roughly six reports from six trial families, one of which
  is null and one of which is confounded. Any pooled estimate must be reported with the
  leave-one-out analysis beside it.

## Amendments

*(none — criteria not yet applied)*
