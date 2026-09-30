"""Phase 4b: four further trial families, all full-text derived from PMC.

Two are properly controlled with both arms reported (almond, pomegranate) and nearly double
the set of computable between-arm effects. Two are uncontrolled before/after designs that
extend the design-gradient analysis.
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
TODAY = dt.date(2026, 8, 22)
WHO = "phase4b_fulltext_extraction"


def P(loc, vc=ValueClass.reported, conf=Confidence.high, note=None):
    return Provenance(value_class=vc, source_locator=loc, extraction_method=ExtractionMethod.manual,
                      extractor=WHO, extraction_date=TODAY, confidence=conf, derivation_note=note)


def Q(v, u, loc="Results", **kw):
    return Quantity(value=v, unit=u, provenance=P(loc, **kw))


def NR(loc):
    return Quantity(value=None, unit=None, provenance=P(loc, vc=ValueClass.not_reported,
                                                       conf=Confidence.medium))


def med(pmid, tp, days, val, sd, n, protocol="uvb", synth=True, p=None, cmp_=None):
    return OutcomeExtraction(
        reported_in_pmid=pmid, outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name="MED", timepoint_label=tp, timepoint_days=days, value_type=ValueType.mean,
        quantity=Q(val, "mJ/cm2", "Table / Results"), dispersion_type=DispersionType.sd,
        dispersion_value=sd, n_analysed=n, protocol_key=protocol, p_value=p,
        p_value_operator="=", use_in_synthesis=synth, comparison=cmp_)


T: list[TrialFamilyExtraction] = []

# ---------------------------------------------------------------- almond (controlled)
NBUVB = UvProtocolExtraction(protocol_key="uvb", source_type=UvSourceType.narrowband_uvb,
                             erythema_scoring=ErythemaScoring.visual_med_24h,
                             reading_time_hours=24, body_site="inner arm")
T.append(TrialFamilyExtraction(
    family_key="almond_2021", family_label="Almonds vs pretzels (isocaloric), 12 weeks",
    design=StudyDesign.rct_parallel, country="United States", n_randomised=39,
    notes="Controlled with an isocaloric snack comparator and both arms fully reported. "
          "Active arm +18.7%, comparator +1.8%. Population is healthy Asian women; more skin "
          "type IV participants in the almond arm, a baseline imbalance the authors note.",
    studies=[StudyReference(pubmed_id="33491323", report_role=ReportRole.primary_outcome_report,
                            title="Almond consumption increased UVB resistance in healthy Asian women",
                            pub_year=2021, journal="J Cosmet Dermatol", pmcid="PMC8451851",
                            open_access=True)],
    uv_protocols=[NBUVB],
    arms=[
        ArmExtraction(arm_key="almond", arm_label="One serving of almonds daily",
                      arm_role=ArmRole.active_intervention, n_allocated=18, n_analysed=18,
                      n_female=18, n_male=0, population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.whole_food,
                          product_name="Almonds, 1.5 oz (246 kcal) daily",
                          duration=Q(12, "weeks", "Methods"),
                          components=[InterventionComponent(nutrient_code="VIT_E",
                                                            daily_dose=NR("Methods"))]),
                      outcomes=[med("33491323", "baseline", 0, 415, 64, 18),
                                med("33491323", "12 weeks", 84, 487, 59, 18, p=0.006,
                                    cmp_="+18.7 (SD 19.2)% vs baseline; pretzel arm +1.8 (SD 11.1)%")]),
        ArmExtraction(arm_key="pretzel", arm_label="One serving of pretzels daily (isocaloric)",
                      arm_role=ArmRole.active_comparator, n_allocated=21, n_analysed=21,
                      n_female=21, n_male=0, population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.whole_food,
                          product_name="Pretzels, 1.8 oz (200 kcal) daily",
                          duration=Q(12, "weeks", "Methods"),
                          components=[InterventionComponent(nutrient_code="TOTAL_FAT",
                                                            daily_dose=NR("Methods"))]),
                      outcomes=[med("33491323", "baseline", 0, 415, 67, 21),
                                med("33491323", "12 weeks", 84, 421, 67, 21)]),
    ]))

# ---------------------------------------------------------------- pomegranate (3-arm controlled)
T.append(TrialFamilyExtraction(
    family_key="pomegranate_2019",
    family_label="Pomegranate juice or extract vs placebo, 12 weeks (three-arm, open label)",
    design=StudyDesign.rct_parallel, country="United States", n_randomised=74,
    notes="Three-arm, randomised, parallel but OPEN LABEL — no blinding, which is a risk-of-bias "
          "concern for a visually scored outcome. Note the placebo arm's MED DECREASED "
          "(384.2 -> 367.2), which is what drives the reported between-group significance.",
    studies=[StudyReference(pubmed_id="31601842", report_role=ReportRole.primary_outcome_report,
                            title="Pomegranate Juice and Extract Consumption Increases the "
                                  "Resistance to UVB-induced Erythema and Changes the Skin Microbiome",
                            pub_year=2019, journal="Sci Rep", pmcid="PMC6787198", open_access=True)],
    uv_protocols=[UvProtocolExtraction(protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
                                       erythema_scoring=ErythemaScoring.visual_med_24h,
                                       reading_time_hours=24, body_site="inner arm")],
    arms=[
        ArmExtraction(arm_key="pom_juice", arm_label="Pomegranate juice",
                      arm_role=ArmRole.active_intervention, n_allocated=24, n_analysed=24,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.whole_food,
                          product_name="Pomegranate juice", duration=Q(12, "weeks", "Methods"),
                          components=[InterventionComponent(nutrient_code="POLYPHENOL",
                                                            daily_dose=NR("Methods"))]),
                      outcomes=[med("31601842", "baseline", 0, 383.6, 95.8, 24),
                                med("31601842", "12 weeks", 84, 418.3, 113.1, 24, p=0.038,
                                    cmp_="vs placebo, p=0.038 on baseline-to-final difference")]),
        ArmExtraction(arm_key="pom_extract", arm_label="Pomegranate extract",
                      arm_role=ArmRole.active_intervention, n_allocated=25, n_analysed=25,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.botanical_extract,
                          product_name="Pomegranate extract", duration=Q(12, "weeks", "Methods"),
                          components=[InterventionComponent(nutrient_code="POLYPHENOL",
                                                            daily_dose=NR("Methods"))]),
                      outcomes=[med("31601842", "baseline", 0, 396.8, 83.6, 25),
                                med("31601842", "12 weeks", 84, 429.6, 81.8, 25, p=0.011,
                                    cmp_="vs placebo, p=0.011 on baseline-to-final difference")]),
        ArmExtraction(arm_key="placebo", arm_label="Placebo",
                      arm_role=ArmRole.placebo_control, n_allocated=25, n_analysed=25,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.placebo, product_name="Placebo",
                          duration=Q(12, "weeks", "Methods")),
                      outcomes=[med("31601842", "baseline", 0, 384.2, 105.6, 25),
                                med("31601842", "12 weeks", 84, 367.2, 90.2, 25,
                                    cmp_="MED decreased over the study period")]),
    ]))

# ---------------------------------------------------------------- VitAox (uncontrolled)
T.append(TrialFamilyExtraction(
    family_key="vitaox_2020",
    family_label="VitAox Ultra multi-antioxidant supplement, open single-arm, 84 days",
    design=StudyDesign.uncontrolled_before_after, country="Spain", n_randomised=30,
    notes="OPEN, single-arm, no control. Ten active ingredients (vitamins A, C, D3, E, selenium, "
          "lycopene, lutein, green tea, Polypodium and grape extracts) — no effect can be "
          "attributed to any one. Reported +8.1% MED at day 84.",
    studies=[StudyReference(pubmed_id="31797305", report_role=ReportRole.primary_outcome_report,
                            title="Prospective Evaluation of the Efficacy of a Food Supplement in "
                                  "Increasing Photoprotection and Improving Selective Markers "
                                  "Related to Skin Photo-Ageing",
                            pub_year=2020, journal="Dermatol Ther (Heidelb)", pmcid="PMC6994571",
                            open_access=True)],
    uv_protocols=[UvProtocolExtraction(protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
                                       erythema_scoring=ErythemaScoring.visual_med_other_timepoint,
                                       reading_time_hours=20, body_site="back")],
    arms=[ArmExtraction(
        arm_key="vitaox", arm_label="VitAox Ultra", arm_role=ArmRole.single_arm_baseline,
        n_allocated=30, n_analysed=30, n_female=28, n_male=2, mean_age=55.6,
        fitzpatrick_reported="I-III", fitzpatrick_min=1, fitzpatrick_max=3,
        population_type=PopulationType.healthy_volunteer,
        intervention=InterventionExtraction(
            intervention_type=InterventionType.multi_component_supplement,
            product_name="VitAox Ultra", duration=Q(84, "days", "Methods"),
            components=[InterventionComponent(nutrient_code=c, daily_dose=NR("Table 1"))
                        for c in ("VIT_A", "VIT_C", "VIT_D", "VIT_E", "SELENIUM", "LYCOPENE",
                                  "LUTEIN", "CATECHIN", "POLYPODIUM", "POLYPHENOL")]),
        outcomes=[
            OutcomeExtraction(reported_in_pmid="31797305",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="baseline", timepoint_days=0,
                              value_type=ValueType.mean, quantity=Q(38.1, "mJ/cm2", "Table 2"),
                              dispersion_type=DispersionType.none, n_analysed=30,
                              protocol_key="uvb", use_in_synthesis=False,
                              synthesis_exclusion_reason="baseline reported without dispersion"),
            OutcomeExtraction(reported_in_pmid="31797305",
                              outcome_domain=OutcomeDomain.erythema_threshold,
                              outcome_name="MED percent change", timepoint_label="84 days",
                              timepoint_days=84,
                              value_type=ValueType.percent_change_from_baseline,
                              quantity=Q(8.1, "%", "Results"), p_value=0.001,
                              p_value_operator="<", n_analysed=30, protocol_key="uvb",
                              use_in_synthesis=False,
                              synthesis_exclusion_reason="uncontrolled single-arm design; "
                                                         "ten-component intervention",
                              comparison="vs baseline; +1.5% at T14, +3.0% T28, +6.1% T56"),
        ])]))

# ---------------------------------------------------------------- Polypodium (uncontrolled)
T.append(TrialFamilyExtraction(
    family_key="polypodium_2013",
    family_label="Oral Polypodium leucotomos in melanoma high-risk patients, before/after",
    design=StudyDesign.uncontrolled_before_after, country="Spain", n_randomised=61,
    notes="Single-arm before/after in MELANOMA HIGH-RISK PATIENTS, not healthy volunteers — an "
          "indirectness concern. MED rose 0.124 -> 0.161 J/cm2 (p<0.05) with no control arm.",
    studies=[StudyReference(pubmed_id="22849563", report_role=ReportRole.primary_outcome_report,
                            title="Benefits of oral Polypodium Leucotomos extract in MM high-risk patients",
                            pub_year=2013, journal="J Eur Acad Dermatol Venereol",
                            pmcid="PMC4556114", open_access=True)],
    uv_protocols=[UvProtocolExtraction(protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
                                       erythema_scoring=ErythemaScoring.visual_med_24h,
                                       reading_time_hours=24)],
    arms=[ArmExtraction(
        arm_key="ple", arm_label="Oral Polypodium leucotomos extract",
        arm_role=ArmRole.single_arm_baseline, n_allocated=61, n_analysed=61,
        population_type=PopulationType.skin_cancer_history,
        intervention=InterventionExtraction(
            intervention_type=InterventionType.botanical_extract,
            product_name="Polypodium leucotomos extract", duration=NR("Methods"),
            components=[InterventionComponent(nutrient_code="POLYPODIUM", daily_dose=NR("Methods"))]),
        outcomes=[
            OutcomeExtraction(reported_in_pmid="22849563",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="baseline", timepoint_days=0,
                              value_type=ValueType.mean, quantity=Q(0.124, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.04,
                              n_analysed=61, protocol_key="uvb", use_in_synthesis=True),
            OutcomeExtraction(reported_in_pmid="22849563",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="post-treatment", timepoint_days=None,
                              value_type=ValueType.mean, quantity=Q(0.161, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.047,
                              n_analysed=61, protocol_key="uvb", p_value=0.05,
                              p_value_operator="<", use_in_synthesis=True,
                              comparison="vs baseline 0.123-0.124 J/cm2; no control arm"),
        ])]))


def main() -> int:
    for t in T:
        (OUT / f"{t.family_key}.json").write_text(t.model_dump_json(indent=2) + "\n")
    print(f"authored {len(T)} trial families\n")
    for t in T:
        print(f"  {t.family_key:20s} {t.design.value:26s} arms={len(t.arms)} "
              f"n={t.n_randomised} synth={len(t.synthesis_outcomes())} confounded={t.is_confounded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
