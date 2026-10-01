"""Author the fatty-acid trial-family extractions as validated JSON.

Every value here is ABSTRACT-DERIVED and marked as such: confidence is capped at medium and
source_locator is 'Abstract'. Full-text verification is a separate, later step -- 10 of these
12 publications are paywalled.

Authoring goes through the Pydantic models so an invalid extraction cannot be written to disk.
The emitted JSON under data/extraction/ is the reviewable artifact.
"""
from __future__ import annotations

import datetime as dt
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.extraction.schemas import (
    ArmExtraction,
    ArmRole,
    Confidence,
    DispersionType,
    ErythemaScoring,
    ExtractionMethod,
    InterventionComponent,
    InterventionExtraction,
    InterventionType,
    OutcomeDomain,
    OutcomeExtraction,
    PopulationType,
    Provenance,
    Quantity,
    ReportRole,
    StudyDesign,
    StudyReference,
    TrialFamilyExtraction,
    UvProtocolExtraction,
    UvSourceType,
    ValueClass,
    ValueType,
)

OUT = pathlib.Path("data/extraction")
OUT.mkdir(parents=True, exist_ok=True)
TODAY = dt.date(2026, 8, 19)
WHO = "phase3_abstract_extraction"


def P(value_class=ValueClass.reported, conf=Confidence.medium, note=None, loc="Abstract"):
    return Provenance(value_class=value_class, source_locator=loc,
                      extraction_method=ExtractionMethod.manual, extractor=WHO,
                      extraction_date=TODAY, confidence=conf, derivation_note=note)


def Q(value, unit, **kw):
    return Quantity(value=value, unit=unit, provenance=P(**kw))


def NR(note="not stated in abstract"):
    return Quantity(value=None, unit=None,
                    provenance=P(value_class=ValueClass.not_reported, note=None, loc=note))


def med_outcome(pmid, timepoint, value, disp_type, disp_value, protocol, days=None,
                synthesis=True, reason=None, p_value=None, name="MED"):
    return OutcomeExtraction(
        reported_in_pmid=pmid, outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name=name, timepoint_label=timepoint, timepoint_days=days,
        value_type=ValueType.mean, quantity=Q(value, "mJ/cm2"),
        dispersion_type=disp_type, dispersion_value=disp_value, protocol_key=protocol,
        p_value=p_value, p_value_operator="<" if p_value else "=",
        use_in_synthesis=synthesis, synthesis_exclusion_reason=reason,
        comparison="vs baseline")


UVB = UvProtocolExtraction(protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
                           erythema_scoring=ErythemaScoring.visual_med_24h,
                           reading_time_hours=24)
SSR = UvProtocolExtraction(protocol_key="ssr", source_type=UvSourceType.solar_simulated,
                           erythema_scoring=ErythemaScoring.visual_med_24h,
                           reading_time_hours=24)

TRIALS: list[TrialFamilyExtraction] = []

# ---------------------------------------------------------------- orengo_1992 (PMID 1417068)
TRIALS.append(TrialFamilyExtraction(
    family_key="orengo_1992", family_label="Fish oil vs placebo, 4 weeks",
    design=StudyDesign.rct_parallel, country="United States", n_randomised=20,
    notes="Dose not stated in abstract. MED reported only as 'a small but statistically "
          "significant increase' -- no point estimate, so no synthesis row can be created.",
    studies=[StudyReference(pubmed_id="1417068", report_role=ReportRole.primary_outcome_report,
                            title="Influence of fish oil supplementation on the minimal erythema dose in humans",
                            pub_year=1992, journal="Arch Dermatol Res")],
    uv_protocols=[UVB],
    arms=[
        ArmExtraction(arm_key="fish_oil", arm_label="Fish oil supplement",
                      arm_role=ArmRole.active_intervention,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.isolated_supplement,
                          product_name="Fish oil", duration=Q(4, "weeks"),
                          components=[InterventionComponent(nutrient_code="EPA", daily_dose=NR())]),
                      outcomes=[OutcomeExtraction(
                          reported_in_pmid="1417068",
                          outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                          timepoint_label="4 weeks", timepoint_days=28, value_type=ValueType.mean,
                          quantity=NR("no point estimate given; direction only"),
                          protocol_key="uvb", use_in_synthesis=False,
                          synthesis_exclusion_reason="no point estimate or dispersion in abstract; "
                                                     "full text required",
                          comparison="vs placebo")]),
        ArmExtraction(arm_key="placebo", arm_label="Placebo", arm_role=ArmRole.placebo_control,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(intervention_type=InterventionType.placebo)),
    ]))

# ---------------------------------------------------------------- rhodes_1994 (PMID 8040603)
TRIALS.append(TrialFamilyExtraction(
    family_key="rhodes_1994", family_label="Fish oil 10 g/day, open label, 3-6 months",
    design=StudyDesign.uncontrolled_before_after, research_group="Rhodes / Photobiology Unit",
    institution="University of Manchester", country="United Kingdom", n_randomised=15,
    notes="No concurrent control. Reported increased epidermal lipid peroxidation (TBARS) "
          "alongside the raised MED -- reduced erythema did not mean reduced oxidative damage.",
    studies=[StudyReference(pubmed_id="8040603", report_role=ReportRole.primary_outcome_report,
                            title="Dietary fish-oil supplementation in humans reduces UVB-erythemal "
                                  "sensitivity but increases epidermal lipid peroxidation",
                            pub_year=1994, journal="J Invest Dermatol",
                            doi="10.1111/1523-1747.ep12392604")],
    uv_protocols=[UVB],
    arms=[ArmExtraction(
        arm_key="fish_oil_10g", arm_label="Fish oil 10 g/day",
        arm_role=ArmRole.single_arm_baseline, n_allocated=15,
        population_type=PopulationType.healthy_volunteer,
        intervention=InterventionExtraction(
            intervention_type=InterventionType.multi_component_supplement,
            product_name="Fish oil 10 g/day (18% EPA, 12% DHA)", duration=Q(6, "months"),
            components=[
                InterventionComponent(nutrient_code="EPA", daily_dose=Q(
                    1.8, "g/day", value_class=ValueClass.derived,
                    note="10 g/day fish oil x 18% EPA = 1.8 g/day")),
                InterventionComponent(nutrient_code="DHA", daily_dose=Q(
                    1.2, "g/day", value_class=ValueClass.derived,
                    note="10 g/day fish oil x 12% DHA = 1.2 g/day")),
            ]),
        outcomes=[
            med_outcome("8040603", "baseline", 18.9, DispersionType.sd, 13.9, "uvb", 0),
            med_outcome("8040603", "6 months", 41.1, DispersionType.sd, 16.6, "uvb", 182.6,
                        p_value=0.01),
            med_outcome("8040603", "post-washout 10 weeks", 23.1, DispersionType.sd, 4.9, "uvb",
                        252.6, synthesis=False,
                        reason="washout timepoint; not the intervention endpoint"),
            OutcomeExtraction(
                reported_in_pmid="8040603",
                outcome_domain=OutcomeDomain.skin_fatty_acid_composition,
                outcome_name="Epidermal total omega-3 (% total fatty acids)",
                timepoint_label="3 months", value_type=ValueType.mean,
                quantity=Q(24.2, "% total fatty acids"), dispersion_type=DispersionType.se,
                dispersion_value=3.9, p_value=0.01, p_value_operator="<",
                comparison="vs baseline 1.8 (SEM 0.4)"),
            OutcomeExtraction(
                reported_in_pmid="8040603", outcome_domain=OutcomeDomain.oxidative_stress,
                outcome_name="TBARS in irradiated skin", timepoint_label="3 months",
                value_type=ValueType.mean, quantity=Q(18.5, "A532/g skin"),
                dispersion_type=DispersionType.se, dispersion_value=2.6,
                p_value=0.01, p_value_operator="<",
                comparison="vs baseline 6.0 (SEM 0.3); INCREASED on fish oil"),
        ])]))

# ---------------------------------------------------------------- rhodes_1995 (PMID 7561154)
TRIALS.append(TrialFamilyExtraction(
    family_key="rhodes_1995", family_label="Fish oil, 3 months, polymorphic light eruption",
    design=StudyDesign.uncontrolled_before_after, research_group="Rhodes / Photobiology Unit",
    institution="University of Manchester", country="United Kingdom", n_randomised=13,
    notes="Population is photosensitive PATIENTS (polymorphic light eruption), not healthy "
          "volunteers -- an indirectness concern for the main synthesis. Dispersion is SEM.",
    studies=[StudyReference(pubmed_id="7561154", report_role=ReportRole.primary_outcome_report,
                            title="Dietary fish oil reduces basal and ultraviolet B-generated PGE2 "
                                  "levels in skin and increases the threshold to provocation of "
                                  "polymorphic light eruption",
                            pub_year=1995, journal="J Invest Dermatol",
                            doi="10.1111/1523-1747.ep12323389")],
    uv_protocols=[UVB],
    arms=[ArmExtraction(
        arm_key="fish_oil", arm_label="Fish oil rich in omega-3 PUFA",
        arm_role=ArmRole.single_arm_baseline, n_allocated=13,
        population_type=PopulationType.photosensitive_patient,
        intervention=InterventionExtraction(
            intervention_type=InterventionType.multi_component_supplement,
            product_name="Fish oil rich in omega-3 PUFA", duration=Q(3, "months"),
            components=[InterventionComponent(nutrient_code="EPA", daily_dose=NR()),
                        InterventionComponent(nutrient_code="DHA", daily_dose=NR())]),
        outcomes=[
            med_outcome("7561154", "baseline", 19.8, DispersionType.se, 2.6, "uvb", 0),
            med_outcome("7561154", "3 months", 33.8, DispersionType.se, 3.7, "uvb", 91.3,
                        p_value=0.01),
            OutcomeExtraction(
                reported_in_pmid="7561154", outcome_domain=OutcomeDomain.inflammatory_mediator,
                outcome_name="Blister fluid PGE2, UVB-irradiated skin", timepoint_label="3 months",
                value_type=ValueType.mean, quantity=Q(9.6, "ng/ml"),
                dispersion_type=DispersionType.se, dispersion_value=2.4,
                p_value=0.05, p_value_operator="<",
                comparison="vs pre-supplementation irradiated 27.2 (SEM 11)"),
        ])]))

# ---------------------------------------------------------------- rhodes_1998 (PMID 9536243)
TRIALS.append(TrialFamilyExtraction(
    family_key="rhodes_1998", family_label="MaxEPA in hydroa vacciniforme, case series",
    design=StudyDesign.case_series, research_group="Rhodes / Photobiology Unit",
    country="United Kingdom", n_randomised=3,
    notes="EXCLUDED from quantitative synthesis: n=3 case series, rare-disease population, "
          "no numeric erythemal thresholds reported.",
    studies=[StudyReference(pubmed_id="9536243", report_role=ReportRole.primary_outcome_report,
                            title="Dietary fish oil as a photoprotective agent in hydroa vacciniforme",
                            pub_year=1998, journal="Br J Dermatol",
                            doi="10.1046/j.1365-2133.1998.02047.x")],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="mono_uva", source_type=UvSourceType.monochromated,
        erythema_scoring=ErythemaScoring.visual_med_other_timepoint,
        wavelength_min_nm=300, wavelength_max_nm=370)],
    arms=[ArmExtraction(
        arm_key="maxepa", arm_label="MaxEPA 5 capsules/day",
        arm_role=ArmRole.single_arm_baseline, n_allocated=3,
        population_type=PopulationType.photosensitive_patient,
        intervention=InterventionExtraction(
            intervention_type=InterventionType.multi_component_supplement,
            product_name="MaxEPA, 5 capsules daily", duration=Q(3, "months"),
            components=[InterventionComponent(nutrient_code="EPA", daily_dose=NR()),
                        InterventionComponent(nutrient_code="DHA", daily_dose=NR())]),
        outcomes=[OutcomeExtraction(
            reported_in_pmid="9536243", outcome_domain=OutcomeDomain.erythema_threshold,
            outcome_name="Erythemal threshold (monochromated UVA/UVB)", timepoint_label="3 months",
            value_type=ValueType.mean, quantity=NR("qualitative only: 'reduced erythemal sensitivity'"),
            protocol_key="mono_uva", use_in_synthesis=False,
            synthesis_exclusion_reason="case series n=3; no numeric threshold data")])]))

# ---------------------------------------------------------------- rhodes_2003 (2 publications)
TRIALS.append(TrialFamilyExtraction(
    family_key="rhodes_2003", family_label="EPA 4 g/day vs oleic acid 4 g/day, 3 months",
    design=StudyDesign.rct_parallel, research_group="Rhodes / Photobiology Unit",
    institution="University of Manchester", country="United Kingdom", n_randomised=42,
    notes="Highest-quality trial in the fatty-acid set: double-blind, randomised, with an active "
          "fatty-acid comparator (oleic acid). Per-arm allocation is not stated in either abstract. "
          "PMID 15362934 is a companion report of the SAME trial (n=28 subset) and must not "
          "contribute a second MED row.",
    studies=[
        StudyReference(pubmed_id="12771037", report_role=ReportRole.primary_outcome_report,
                       title="Effect of eicosapentaenoic acid, an omega-3 polyunsaturated fatty acid, "
                             "on UVR-related cancer risk in humans. An assessment of early genotoxic markers",
                       pub_year=2003, journal="Carcinogenesis", doi="10.1093/carcin/bgg038"),
        StudyReference(pubmed_id="15362934", report_role=ReportRole.companion_report,
                       title="Influence of eicosapentaenoic acid on ultraviolet-B generation of "
                             "prostaglandin-E2 and proinflammatory cytokines in human skin in vivo",
                       pub_year=2004, journal="Photochem Photobiol",
                       doi="10.1562/2004-01-27-RA-066"),
    ],
    uv_protocols=[SSR],
    arms=[
        ArmExtraction(
            arm_key="epa_4g", arm_label="EPA 4 g/day", arm_role=ArmRole.active_intervention,
            population_type=PopulationType.healthy_volunteer,
            intervention=InterventionExtraction(
                intervention_type=InterventionType.isolated_supplement,
                product_name="Purified EPA (95% ethyl esters)", duration=Q(3, "months"),
                components=[InterventionComponent(nutrient_code="EPA", daily_dose=Q(4, "g/day"))]),
            outcomes=[
                med_outcome("12771037", "baseline", 36.0, DispersionType.sd, 10.0, "ssr", 0),
                med_outcome("12771037", "3 months", 49.0, DispersionType.sd, 16.0, "ssr", 91.3,
                            p_value=0.01),
                OutcomeExtraction(
                    reported_in_pmid="12771037", outcome_domain=OutcomeDomain.dna_damage,
                    outcome_name="UVR-induced epidermal p53+ cells per 100 cells",
                    timepoint_label="3 months", value_type=ValueType.mean,
                    quantity=Q(8.0, "positive cells/100 epidermal cells"),
                    dispersion_type=DispersionType.sd, dispersion_value=4.0,
                    p_value=0.01, p_value_operator="<",
                    comparison="vs baseline 16 (SD 5)"),
                OutcomeExtraction(
                    reported_in_pmid="15362934", outcome_domain=OutcomeDomain.inflammatory_mediator,
                    outcome_name="UVB-induced blister fluid PGE2", timepoint_label="3 months",
                    value_type=ValueType.mean,
                    quantity=NR("described as 'abolished'; no point estimate in abstract"),
                    comparison="vs baseline; abolished after EPA but not oleic acid"),
            ]),
        ArmExtraction(
            arm_key="oleic_4g", arm_label="Oleic acid 4 g/day", arm_role=ArmRole.active_comparator,
            population_type=PopulationType.healthy_volunteer,
            intervention=InterventionExtraction(
                intervention_type=InterventionType.isolated_supplement,
                product_name="Oleic acid", duration=Q(3, "months"),
                components=[InterventionComponent(nutrient_code="OA", daily_dose=Q(4, "g/day"))]),
            outcomes=[OutcomeExtraction(
                reported_in_pmid="12771037", outcome_domain=OutcomeDomain.erythema_threshold,
                outcome_name="MED", timepoint_label="3 months", value_type=ValueType.mean,
                quantity=NR("comparator arm MED not given numerically in abstract"),
                protocol_key="ssr", use_in_synthesis=False,
                synthesis_exclusion_reason="control-arm values not reported in abstract; "
                                           "full text required for a between-arm effect size")]),
    ]))

# ---------------------------------------------------------------- pilkington_2013 (3 publications)
TRIALS.append(TrialFamilyExtraction(
    family_key="pilkington_2013", family_label="EPA-rich n-3 PUFA 5 g/day vs control lipid, 12 weeks",
    design=StudyDesign.rct_parallel, research_group="Rhodes / Photobiology Unit",
    institution="University of Manchester", country="United Kingdom", n_randomised=79,
    notes="THREE publications, ONE trial. Primary outcome is photoimmunosuppression, not MED, so "
          "this trial contributes nothing to the erythema synthesis despite being the largest in "
          "the set. Included for H5 (biological response without an erythema change).",
    studies=[
        StudyReference(pubmed_id="23364005", report_role=ReportRole.primary_outcome_report,
                       title="Randomized controlled trial of oral omega-3 PUFA in solar-simulated "
                             "radiation-induced suppression of human cutaneous immune responses",
                       pub_year=2013, journal="Am J Clin Nutr", doi="10.3945/ajcn.112.049494"),
        StudyReference(pubmed_id="24311515", report_role=ReportRole.companion_report,
                       title="Impact of EPA ingestion on COX- and LOX-mediated eicosanoid synthesis "
                             "in skin with and without a pro-inflammatory UVR challenge",
                       pub_year=2014, journal="Mol Nutr Food Res", doi="10.1002/mnfr.201300405",
                       pmcid="PMC4377077", open_access=True),
        StudyReference(pubmed_id="27572109", report_role=ReportRole.companion_report,
                       title="Effect of oral eicosapentaenoic acid on epidermal Langerhans cell "
                             "numbers and PGD2 production in UVR-exposed human skin",
                       pub_year=2016, journal="Exp Dermatol", doi="10.1111/exd.13177"),
    ],
    uv_protocols=[SSR],
    arms=[
        ArmExtraction(
            arm_key="n3_5g", arm_label="n-3 PUFA lipid 5 g/day (70% EPA, 10% DHA)",
            arm_role=ArmRole.active_intervention, n_analysed=40,
            population_type=PopulationType.healthy_volunteer,
            fitzpatrick_reported="I-II", fitzpatrick_min=1, fitzpatrick_max=2,
            intervention=InterventionExtraction(
                intervention_type=InterventionType.multi_component_supplement,
                product_name="EPA-rich lipid 5 g/day", duration=Q(12, "weeks"),
                components=[
                    InterventionComponent(nutrient_code="EPA", daily_dose=Q(
                        3.5, "g/day", value_class=ValueClass.derived,
                        note="5 g/day lipid x 70% EPA = 3.5 g/day")),
                    InterventionComponent(nutrient_code="DHA", daily_dose=Q(
                        0.5, "g/day", value_class=ValueClass.derived,
                        note="5 g/day lipid x 10% DHA = 0.5 g/day")),
                ]),
            outcomes=[
                OutcomeExtraction(
                    reported_in_pmid="23364005", outcome_domain=OutcomeDomain.immune_function,
                    outcome_name="Reduction in SSR photoimmunosuppression vs control (nickel CHS)",
                    timepoint_label="12 weeks", value_type=ValueType.mean,
                    quantity=Q(6.9, "% absolute difference"), dispersion_type=DispersionType.ci95,
                    ci_low=-2.1, ci_high=15.9,
                    comparison="n-3 vs control, all SSR doses pooled; NOT statistically significant"),
                OutcomeExtraction(
                    reported_in_pmid="23364005", outcome_domain=OutcomeDomain.immune_function,
                    outcome_name="Reduction in SSR photoimmunosuppression vs control at 3.8 J/cm2",
                    timepoint_label="12 weeks", value_type=ValueType.mean,
                    quantity=Q(11.0, "% absolute difference"), dispersion_type=DispersionType.ci95,
                    ci_low=0.5, ci_high=21.4, comparison="n-3 vs control at 3.8 J/cm2 SSR"),
                OutcomeExtraction(
                    reported_in_pmid="24311515", outcome_domain=OutcomeDomain.lipid_mediator,
                    outcome_name="Skin PGE2:PGE3 ratio, UVR-exposed", timepoint_label="12 weeks",
                    value_type=ValueType.ratio, quantity=Q(12.0, "ratio"),
                    p_value=0.01, p_value_operator="<", comparison="vs control 54:1"),
                OutcomeExtraction(
                    reported_in_pmid="27572109", outcome_domain=OutcomeDomain.immune_function,
                    outcome_name="Epidermal Langerhans cell number after UVR",
                    timepoint_label="12 weeks", value_type=ValueType.mean,
                    quantity=NR("NULL result: no between-group effect; no estimate given"),
                    comparison="no between-group effect of EPA"),
            ]),
        ArmExtraction(
            arm_key="control_lipid", arm_label="Control lipid 5 g/day",
            arm_role=ArmRole.placebo_control, n_analysed=33,
            population_type=PopulationType.healthy_volunteer,
            intervention=InterventionExtraction(intervention_type=InterventionType.placebo,
                                                product_name="Control lipid",
                                                duration=Q(12, "weeks"))),
    ]))

# ---------------------------------------------------------------- kendall_2019 (PMID 31518521)
TRIALS.append(TrialFamilyExtraction(
    family_key="kendall_2019", family_label="Oral EPA vs DHA, 10 weeks, head-to-head",
    design=StudyDesign.rct_parallel, research_group="Rhodes / Nicolaou",
    institution="University of Manchester", country="United Kingdom",
    notes="THE PIVOTAL NULL. Erythema explicitly unchanged ('did not alter the erythemal response, "
          "either the sunburn threshold or the resolution of erythema') while the epidermal lipid "
          "mediator profile and immune cell infiltration changed markedly. Erythema was scored by "
          "spectrophotometric haemoglobin index, NOT visual MED -- not poolable with the visual-MED "
          "studies without an explicit decision. FULL TEXT RETRIEVED AND CHECKED (PMC6902719, "
          "Phase 4b): the erythema magnitude is genuinely not reported in the article; the "
          "statement is qualitative and the underlying readings sit in supplementary material. "
          "Pre-supplementation MED used a geometric series of 10 doses, 8-80 mJ/cm2, upper buttock.",
    studies=[StudyReference(pubmed_id="31518521", report_role=ReportRole.primary_outcome_report,
                            title="Dynamics of the human skin mediator lipidome in response to "
                                  "dietary omega-3 fatty acid supplementation",
                            pub_year=2019, journal="FASEB J", doi="10.1096/fj.201901501R",
                            pmcid="PMC6902719", open_access=True)],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="ssr_hb", source_type=UvSourceType.solar_simulated,
        erythema_scoring=ErythemaScoring.spectrophotometric_erythema_index)],
    arms=[
        ArmExtraction(
            arm_key="epa", arm_label="Oral EPA", arm_role=ArmRole.active_intervention,
            population_type=PopulationType.healthy_volunteer,
            intervention=InterventionExtraction(
                intervention_type=InterventionType.isolated_supplement, product_name="EPA",
                duration=Q(10, "weeks"),
                components=[InterventionComponent(nutrient_code="EPA", daily_dose=NR())]),
            outcomes=[
                OutcomeExtraction(
                    reported_in_pmid="31518521", outcome_domain=OutcomeDomain.erythema_threshold,
                    outcome_name="Sunburn threshold (spectrophotometric haemoglobin index)",
                    timepoint_label="10 weeks", value_type=ValueType.mean,
                    quantity=NR("full text checked (PMC6902719); magnitude not reported in article"),
                    protocol_key="ssr_hb",
                    use_in_synthesis=False,
                    synthesis_exclusion_reason="explicit NULL reported without a point estimate; "
                                               "direction extractable, magnitude is not",
                    comparison="no change in erythemal response vs baseline or comparator"),
                OutcomeExtraction(
                    reported_in_pmid="31518521", outcome_domain=OutcomeDomain.lipid_mediator,
                    outcome_name="Arachidonic-acid-derived proinflammatory lipids after UVR",
                    timepoint_label="10 weeks", value_type=ValueType.mean,
                    quantity=NR("attenuation reported without a point estimate"),
                    comparison="EPA more effective than DHA at reducing AA-derived lipids"),
            ]),
        ArmExtraction(
            arm_key="dha", arm_label="Oral DHA", arm_role=ArmRole.active_comparator,
            population_type=PopulationType.healthy_volunteer,
            intervention=InterventionExtraction(
                intervention_type=InterventionType.isolated_supplement, product_name="DHA",
                duration=Q(10, "weeks"),
                components=[InterventionComponent(nutrient_code="DHA", daily_dose=NR())]),
            outcomes=[OutcomeExtraction(
                reported_in_pmid="31518521", outcome_domain=OutcomeDomain.immune_function,
                outcome_name="Langerhans cell migration after UVR", timepoint_label="10 weeks",
                value_type=ValueType.mean,
                quantity=NR("abrogation reported without a point estimate"),
                comparison="DHA abrogated LC migration; EPA did not")]),
    ]))

# ---------------------------------------------------------------- bend_2018 (PMID 28884844)
TRIALS.append(TrialFamilyExtraction(
    family_key="bend_2018", family_label="Bend Skincare Anti-Aging Formula, open label, 8 weeks",
    design=StudyDesign.uncontrolled_before_after, country="United States", n_randomised=28,
    notes="CONFOUNDED: five active ingredients. The +84% MED cannot be attributed to omega-3. "
          "Open-label and single-arm. Sensitivity analysis only.",
    studies=[StudyReference(pubmed_id="28884844", report_role=ReportRole.primary_outcome_report,
                            title="An open-label clinical trial assessing the efficacy and safety of "
                                  "Bend Skincare Anti-Aging Formula on minimal erythema dose in skin",
                            pub_year=2018, journal="Photodermatol Photoimmunol Photomed",
                            doi="10.1111/phpp.12350")],
    uv_protocols=[SSR],
    arms=[ArmExtraction(
        arm_key="bend_formula", arm_label="Bend Skincare Anti-Aging Formula, 4 capsules/day",
        arm_role=ArmRole.single_arm_baseline, n_allocated=28,
        population_type=PopulationType.healthy_volunteer,
        fitzpatrick_reported="I-III", fitzpatrick_min=1, fitzpatrick_max=3,
        intervention=InterventionExtraction(
            intervention_type=InterventionType.multi_component_supplement,
            product_name="Bend Skincare Anti-Aging Formula", duration=Q(8, "weeks"),
            components=[
                InterventionComponent(nutrient_code="EPA", daily_dose=Q(
                    1.4, "g/day", value_class=ValueClass.imputed,
                    note="abstract gives combined 'EPA + DHA 1400 mg'; split not reported, "
                         "recorded against EPA with DHA flagged not_reported")),
                InterventionComponent(nutrient_code="DHA", daily_dose=NR(
                    "EPA/DHA split not reported; combined dose recorded on EPA")),
                InterventionComponent(nutrient_code="GLA", daily_dose=Q(0.12, "g/day")),
                InterventionComponent(nutrient_code="LUTEIN", daily_dose=Q(0.005, "g/day")),
                InterventionComponent(nutrient_code="VIT_D", daily_dose=Q(
                    25.0, "ug/day", value_class=ValueClass.derived,
                    note="1000 IU x 0.025 ug/IU per ref.unit_conversions")),
            ]),
        outcomes=[
            OutcomeExtraction(
                reported_in_pmid="28884844", outcome_domain=OutcomeDomain.erythema_threshold,
                outcome_name="MED percent change", timepoint_label="4 weeks", timepoint_days=28,
                value_type=ValueType.percent_change_from_baseline, quantity=Q(39.0, "%"),
                protocol_key="ssr", p_value=0.001, p_value_operator="<", use_in_synthesis=False,
                synthesis_exclusion_reason="confounded multi-component intervention; "
                                           "sensitivity analysis only",
                comparison="vs baseline"),
            OutcomeExtraction(
                reported_in_pmid="28884844", outcome_domain=OutcomeDomain.erythema_threshold,
                outcome_name="MED percent change", timepoint_label="8 weeks", timepoint_days=56,
                value_type=ValueType.percent_change_from_baseline, quantity=Q(84.0, "%"),
                protocol_key="ssr", p_value=0.001, p_value_operator="<", use_in_synthesis=False,
                synthesis_exclusion_reason="confounded multi-component intervention; "
                                           "sensitivity analysis only",
                comparison="vs baseline"),
        ])]))


def main() -> int:
    for t in TRIALS:
        path = OUT / f"{t.family_key}.json"
        path.write_text(t.model_dump_json(indent=2, exclude_none=False) + "\n")
    print(f"authored {len(TRIALS)} trial families -> {OUT}/\n")
    print(f"{'family_key':20s} {'design':26s} {'pubs':>4s} {'arms':>4s} {'n':>5s} {'synth':>5s}  confounded")
    for t in sorted(TRIALS, key=lambda x: x.family_key):
        print(f"{t.family_key:20s} {t.design.value:26s} {len(t.studies):4d} {len(t.arms):4d} "
              f"{t.n_randomised or '-'!s:>5s} {len(t.synthesis_outcomes()):5d}  {t.is_confounded}")
    tot_pubs = sum(len(t.studies) for t in TRIALS)
    tot_n = sum(t.n_randomised or 0 for t in TRIALS)
    print(f"\n{len(TRIALS)} trials / {tot_pubs} publications / {tot_n} participants "
          f"(n stated for {sum(1 for t in TRIALS if t.n_randomised)} trials)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
