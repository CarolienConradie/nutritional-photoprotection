"""Author the Phase 3b antioxidant/botanical trial-family extractions.

Unlike the fatty-acid set, these are FULL-TEXT derived: all seven publications were retrieved
from PMC under a Creative Commons licence (see data/metadata/fulltext_manifest.json), so
values carry source_locator references to Results sections and tables, and confidence is
'high' where a number was read directly from a table.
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

OUT = pathlib.Path("data/extraction"); OUT.mkdir(parents=True, exist_ok=True)
TODAY = dt.date(2026, 8, 21)
WHO = "phase3b_fulltext_extraction"


def P(loc, vc=ValueClass.reported, conf=Confidence.high, note=None):
    return Provenance(value_class=vc, source_locator=loc, extraction_method=ExtractionMethod.manual,
                      extractor=WHO, extraction_date=TODAY, confidence=conf, derivation_note=note)


def Q(v, u, loc="Results", **kw):
    return Quantity(value=v, unit=u, provenance=P(loc, **kw))


def NR(loc, note):
    return Quantity(value=None, unit=None,
                    provenance=P(loc, vc=ValueClass.not_reported, conf=Confidence.medium))


T: list[TrialFamilyExtraction] = []

# ============================================================ green tea catechins (NCT01032031)
GTC = InterventionExtraction(
    intervention_type=InterventionType.multi_component_supplement,
    product_name="Green tea catechins 540 mg + vitamin C 50 mg, twice daily",
    duration=Q(12, "weeks", "Methods"),
    components=[
        InterventionComponent(nutrient_code="CATECHIN", daily_dose=Q(
            1080, "mg/day", "Methods", vc=ValueClass.derived,
            note="540 mg twice daily = 1080 mg/day")),
        InterventionComponent(nutrient_code="VIT_C", daily_dose=Q(
            100, "mg/day", "Methods", vc=ValueClass.derived,
            note="50 mg twice daily = 100 mg/day")),
    ])

def gtc_med(pmid, arm_tp, median, lo, hi, synth=True, reason=None):
    return OutcomeExtraction(
        reported_in_pmid=pmid, outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name="MED", timepoint_label=arm_tp,
        timepoint_days=0 if arm_tp == "baseline" else 84,
        value_type=ValueType.median, quantity=Q(median, "mJ/cm2", "Table 2 / Results"),
        dispersion_type=DispersionType.iqr, ci_low=lo, ci_high=hi,
        protocol_key="ssr", n_analysed=25, use_in_synthesis=synth,
        synthesis_exclusion_reason=reason, comparison="active vs placebo, non-significant")

T.append(TrialFamilyExtraction(
    family_key="greentea_2015", family_label="Green tea catechins + vitamin C vs placebo, 12 weeks",
    design=StudyDesign.rct_parallel, registry_id="NCT01032031",
    research_group="Rhodes / Photobiology Unit", institution="Salford Royal Hospital, Manchester",
    country="United Kingdom", n_randomised=50,
    notes="TWO publications, ONE trial (NCT01032031 confirmed in both). PMID 35279873 reports "
          "dermal extracellular matrix outcomes from the same 50 participants and uses MED only "
          "as a challenge dose, not as an outcome. Primary MED result is NULL.",
    studies=[
        StudyReference(pubmed_id="26178731", report_role=ReportRole.primary_outcome_report,
                       title="A randomized controlled trial of green tea catechins in protection "
                             "against ultraviolet radiation-induced cutaneous inflammation",
                       pub_year=2015, journal="Am J Clin Nutr", pmcid="PMC4548173",
                       open_access=True),
        StudyReference(pubmed_id="35279873", report_role=ReportRole.companion_report,
                       title="Ultraviolet radiation-induced degradation of dermal extracellular "
                             "matrix and protection by green tea catechins: a randomized controlled trial",
                       pub_year=2022, journal="Br J Dermatol", pmcid="PMC9320810",
                       open_access=True),
    ],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="ssr", source_type=UvSourceType.solar_simulated,
        erythema_scoring=ErythemaScoring.visual_med_24h, reading_time_hours=24,
        body_site="upper buttock")],
    arms=[
        ArmExtraction(arm_key="gtc", arm_label="GTC 1080 mg/day + vitamin C",
                      arm_role=ArmRole.active_intervention, n_allocated=25, n_analysed=25,
                      n_male=6, n_female=19, mean_age=36.0, sd_age=13.6,
                      fitzpatrick_reported="I-II", fitzpatrick_min=1, fitzpatrick_max=2,
                      population_type=PopulationType.healthy_volunteer, intervention=GTC,
                      outcomes=[gtc_med("26178731", "baseline", 28, 12, 48),
                                gtc_med("26178731", "12 weeks", 28, 20, 28),
                                OutcomeExtraction(
                                    reported_in_pmid="35279873",
                                    outcome_domain=OutcomeDomain.photoaging,
                                    outcome_name="Dermal area covered by collagen fibres, 3x MED UVR",
                                    timepoint_label="baseline", value_type=ValueType.mean,
                                    quantity=Q(46.3, "% dermal area", "Results"),
                                    dispersion_type=DispersionType.sd, dispersion_value=9.1,
                                    p_value=0.001, p_value_operator="<",
                                    comparison="vs unexposed skin 51.8 (SD 8.2); UVR effect, not intervention effect")]),
        ArmExtraction(arm_key="placebo", arm_label="Placebo", arm_role=ArmRole.placebo_control,
                      n_allocated=25, n_analysed=25, n_male=7, n_female=18,
                      mean_age=35.0, sd_age=12.3, fitzpatrick_reported="I-II",
                      fitzpatrick_min=1, fitzpatrick_max=2,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.placebo, product_name="Placebo",
                          duration=Q(12, "weeks", "Methods")),
                      outcomes=[gtc_med("26178731", "baseline", 28, 7, 48),
                                gtc_med("26178731", "12 weeks", 20, 20, 28)]),
    ]))

# ============================================================ chocolate flavanols
T.append(TrialFamilyExtraction(
    family_key="chocolate_2014", family_label="High- vs low-flavanol chocolate 30 g/day, 12 weeks",
    design=StudyDesign.rct_parallel, institution="Institute of Nutrition and Functional Foods (INAF)",
    country="Canada",
    notes="NULL primary result: high-flavanol chocolate had no effect on MED at 6, 9 or 12 weeks "
          "versus low-flavanol control. Both groups increased similarly. Per-arm n not captured "
          "during extraction. Comparator is low-flavanol chocolate, not an inert placebo.",
    studies=[StudyReference(pubmed_id="24970388", report_role=ReportRole.primary_outcome_report,
                            title="Chocolate flavanols and skin photoprotection: a parallel, "
                                  "double-blind, randomized clinical trial",
                            pub_year=2014, journal="Nutr J", pmcid="PMC4082621", open_access=True)],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="nbuvb", source_type=UvSourceType.narrowband_uvb,
        erythema_scoring=ErythemaScoring.visual_med_24h, reading_time_hours=24,
        peak_wavelength_nm=311, lamp_model="Durham erythema dose tester")],
    arms=[
        ArmExtraction(arm_key="hfc", arm_label="High-flavanol chocolate 30 g/day",
                      arm_role=ArmRole.active_intervention,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.whole_food,
                          product_name="High-flavanol chocolate, 30 g/day",
                          duration=Q(12, "weeks", "Methods"),
                          components=[InterventionComponent(
                              nutrient_code="FLAVANOL",
                              daily_dose=NR("Methods", "flavanol content per 30 g not captured"))]),
                      outcomes=[
                          OutcomeExtraction(
                              reported_in_pmid="24970388",
                              outcome_domain=OutcomeDomain.erythema_threshold,
                              outcome_name="MED change from baseline", timepoint_label="12 weeks",
                              timepoint_days=84,
                              value_type=ValueType.mean_change_from_baseline,
                              quantity=Q(0.0252, "J/cm2", "Table 2 / Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.1099,
                              protocol_key="nbuvb", use_in_synthesis=True,
                              comparison="vs low-flavanol control; no significant between-group difference"),
                          OutcomeExtraction(
                              reported_in_pmid="24970388",
                              outcome_domain=OutcomeDomain.erythema_threshold,
                              outcome_name="MED change over washout", timepoint_label="15 weeks (post-washout)",
                              timepoint_days=105,
                              value_type=ValueType.mean_change_from_baseline,
                              quantity=Q(-0.0248, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.1145,
                              protocol_key="nbuvb", use_in_synthesis=False,
                              synthesis_exclusion_reason="washout timepoint, not the intervention endpoint",
                              comparison="mean difference vs LFC -0.0417"),
                      ]),
        ArmExtraction(arm_key="lfc", arm_label="Low-flavanol chocolate 30 g/day",
                      arm_role=ArmRole.active_comparator,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.whole_food,
                          product_name="Low-flavanol chocolate, 30 g/day",
                          duration=Q(12, "weeks", "Methods"),
                          components=[InterventionComponent(
                              nutrient_code="FLAVANOL",
                              daily_dose=NR("Methods", "low-flavanol comparator content not captured"))]),
                      outcomes=[OutcomeExtraction(
                          reported_in_pmid="24970388",
                          outcome_domain=OutcomeDomain.erythema_threshold,
                          outcome_name="MED change over washout", timepoint_label="15 weeks (post-washout)",
                          value_type=ValueType.mean_change_from_baseline,
                          quantity=Q(0.0168, "J/cm2", "Results"),
                          dispersion_type=DispersionType.sd, dispersion_value=0.1698,
                          protocol_key="nbuvb", use_in_synthesis=False,
                          synthesis_exclusion_reason="washout timepoint, not the intervention endpoint")]),
    ]))

# ============================================================ melon concentrate
def melon_pct(tp, days, pct, p):
    return OutcomeExtraction(
        reported_in_pmid="29614719", outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name="MED percent change", timepoint_label=tp, timepoint_days=days,
        value_type=ValueType.percent_change_from_baseline, quantity=Q(pct, "%", "Results / Table 1"),
        protocol_key="uvb", p_value=p, p_value_operator="<" if p <= 0.0001 else "=",
        use_in_synthesis=(tp == "D34"), n_analysed=22,
        synthesis_exclusion_reason=None if tp == "D34" else "interim timepoint; D34 is the endpoint",
        comparison="vs baseline D1; vs placebo at D34 p=0.0205")

T.append(TrialFamilyExtraction(
    family_key="melon_2018", family_label="Melon concentrate supplement vs placebo, 34 days",
    design=StudyDesign.rct_parallel, country="France", n_randomised=None,
    notes="The trial also had topical cream arms, which are out of scope (oral route only). "
          "Only the oral supplement and placebo arms are extracted. Absolute MED values in "
          "Table 1 are in an unstated unit and were not extracted; percent changes are used.",
    studies=[StudyReference(pubmed_id="29614719", report_role=ReportRole.primary_outcome_report,
                            title="A Specific Melon Concentrate Exhibits Photoprotective Effects "
                                  "from Antioxidant Activity in Healthy Adults",
                            pub_year=2018, journal="Nutrients", pmcid="PMC5946222",
                            open_access=True)],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
        erythema_scoring=ErythemaScoring.visual_med_24h, reading_time_hours=24)],
    arms=[
        ArmExtraction(arm_key="supplement", arm_label="Melon concentrate supplement",
                      arm_role=ArmRole.active_intervention, n_allocated=22, n_analysed=22,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.botanical_extract,
                          product_name="Melon concentrate (SOD-rich)",
                          duration=Q(34, "days", "Methods"),
                          components=[InterventionComponent(
                              nutrient_code="SOD",
                              daily_dose=NR("Methods", "SOD content per dose not captured"))]),
                      outcomes=[melon_pct("D6", 6, 0.0, 0.05), melon_pct("D30", 30, 17.3, 0.0001),
                                melon_pct("D34", 34, 17.8, 0.0001)]),
        ArmExtraction(arm_key="placebo", arm_label="Placebo", arm_role=ArmRole.placebo_control,
                      n_allocated=22, n_analysed=22,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.placebo, product_name="Placebo",
                          duration=Q(34, "days", "Methods"))),
    ]))

# ============================================================ astaxanthin
T.append(TrialFamilyExtraction(
    family_key="astaxanthin_2018", family_label="Astaxanthin vs placebo, 9 weeks",
    design=StudyDesign.rct_parallel, country="Japan", n_randomised=23,
    notes="Split result: the raw post-supplementation MED did NOT differ significantly between "
          "groups (p=0.162), but the change from baseline did. Reporting only the change score "
          "would overstate the finding. Small trial (n=12 vs 11).",
    studies=[StudyReference(pubmed_id="29941810", report_role=ReportRole.primary_outcome_report,
                            title="The Protective Role of Astaxanthin for UV-Induced Skin "
                                  "Deterioration in Healthy People-A Randomized, Double-Blind, "
                                  "Placebo-Controlled Trial",
                            pub_year=2018, journal="Nutrients", pmcid="PMC6073124",
                            open_access=True)],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
        erythema_scoring=ErythemaScoring.visual_med_24h, reading_time_hours=24)],
    arms=[
        ArmExtraction(arm_key="astaxanthin", arm_label="Astaxanthin",
                      arm_role=ArmRole.active_intervention, n_allocated=12, n_analysed=12,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.isolated_supplement,
                          product_name="Astaxanthin", duration=Q(9, "weeks", "Methods"),
                          components=[InterventionComponent(
                              nutrient_code="ASTAXANTHIN",
                              daily_dose=NR("Methods", "daily dose not captured during extraction"))]),
                      outcomes=[
                          OutcomeExtraction(
                              reported_in_pmid="29941810",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="baseline", timepoint_days=0, value_type=ValueType.mean,
                              quantity=Q(42.7, "mJ/cm2", "Table 1"),
                              dispersion_type=DispersionType.sd, dispersion_value=3.98,
                              protocol_key="uvb", n_analysed=12, use_in_synthesis=True),
                          OutcomeExtraction(
                              reported_in_pmid="29941810",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="9 weeks", timepoint_days=63, value_type=ValueType.mean,
                              quantity=Q(48.4, "mJ/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=8.2,
                              protocol_key="uvb", n_analysed=12, p_value=0.162,
                              use_in_synthesis=True,
                              comparison="vs placebo 44.0 (SD 6.2); between-group NOT significant (p=0.162)"),
                      ]),
        ArmExtraction(arm_key="placebo", arm_label="Placebo", arm_role=ArmRole.placebo_control,
                      n_allocated=11, n_analysed=11,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.placebo, product_name="Placebo",
                          duration=Q(9, "weeks", "Methods")),
                      outcomes=[OutcomeExtraction(
                          reported_in_pmid="29941810",
                          outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                          timepoint_label="9 weeks", timepoint_days=63, value_type=ValueType.mean,
                          quantity=Q(44.0, "mJ/cm2", "Results"),
                          dispersion_type=DispersionType.sd, dispersion_value=6.2,
                          protocol_key="uvb", n_analysed=11, use_in_synthesis=True)]),
    ]))

# ============================================================ avocado
T.append(TrialFamilyExtraction(
    family_key="avocado_2022", family_label="Daily avocado vs control diet, 8 weeks",
    design=StudyDesign.rct_parallel, country="United States", n_randomised=40,
    notes="NULL: no significant between-group difference in MED at 8 weeks; both groups showed a "
          "non-significant upward trend (avocado p=0.447). Numeric MED values are in Table 2, "
          "which was not machine-readable in the retrieved XML; recorded as not_reported pending "
          "a second pass.",
    studies=[StudyReference(pubmed_id="35037373", report_role=ReportRole.primary_outcome_report,
                            title="Avocado Consumption Increased Skin Elasticity and Firmness in "
                                  "Women - A Pilot Study",
                            pub_year=2022, journal="J Cosmet Dermatol", pmcid="PMC9786235",
                            open_access=True)],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
        erythema_scoring=ErythemaScoring.visual_med_24h, reading_time_hours=24)],
    arms=[
        ArmExtraction(arm_key="avocado", arm_label="One avocado per day",
                      arm_role=ArmRole.active_intervention, n_analysed=21,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.whole_food,
                          product_name="One avocado daily", duration=Q(8, "weeks", "Methods"),
                          components=[InterventionComponent(
                              nutrient_code="LUTEIN",
                              daily_dose=NR("Methods", "carotenoid content per avocado not captured"))]),
                      outcomes=[OutcomeExtraction(
                          reported_in_pmid="35037373",
                          outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                          timepoint_label="8 weeks", timepoint_days=56, value_type=ValueType.mean,
                          quantity=NR("Table 2", "value not machine-readable in retrieved XML"),
                          protocol_key="uvb", p_value=0.447, n_analysed=21,
                          use_in_synthesis=False,
                          synthesis_exclusion_reason="point estimate not extracted; second full-text pass required",
                          comparison="vs control; no significant between-group difference")]),
        ArmExtraction(arm_key="control", arm_label="Control diet", arm_role=ArmRole.no_treatment_control,
                      n_analysed=19, population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.no_intervention,
                          product_name="Habitual diet", duration=Q(8, "weeks", "Methods"))),
    ]))

# ============================================================ red orange + Polypodium + vitamins
T.append(TrialFamilyExtraction(
    family_key="redorange_2025",
    family_label="Polypodium leucotomos + red orange extract + vitamins A/C/D/E vs placebo, 8 weeks",
    design=StudyDesign.rct_parallel, country="Poland", n_randomised=52,
    notes="CONFOUNDED: six active ingredients. The +23.8% MED increase cannot be attributed to any "
          "one component. Well conducted otherwise (double-blind, placebo-controlled).",
    studies=[StudyReference(pubmed_id="40218997", report_role=ReportRole.primary_outcome_report,
                            title="Effects of Eight-Week Supplementation Containing Red Orange and "
                                  "Polypodium leucotomos Extracts on UVB-Induced Skin Response",
                            pub_year=2025, journal="Nutrients", pmcid="PMC11990338",
                            open_access=True)],
    uv_protocols=[UvProtocolExtraction(
        protocol_key="uvb", source_type=UvSourceType.broadband_uvb,
        erythema_scoring=ErythemaScoring.visual_med_24h, reading_time_hours=24,
        wavelength_min_nm=310, wavelength_max_nm=315,
        lamp_model="Dermalight 80 MED Tester UVB", body_site="lumbar region")],
    arms=[
        ArmExtraction(arm_key="ip", arm_label="PLE + ROE + vitamins A, C, D, E",
                      arm_role=ArmRole.active_intervention, n_allocated=27, n_analysed=27,
                      fitzpatrick_reported="I-III", fitzpatrick_min=1, fitzpatrick_max=3,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.multi_component_supplement,
                          product_name="Syrup with Polypodium leucotomos and red orange extract",
                          duration=Q(8, "weeks", "Methods"),
                          components=[InterventionComponent(nutrient_code=c,
                                      daily_dose=NR("Methods", "per-component dose not captured"))
                                      for c in ("POLYPODIUM", "POLYPHENOL", "VIT_A", "VIT_C",
                                                "VIT_D", "VIT_E")]),
                      outcomes=[
                          OutcomeExtraction(
                              reported_in_pmid="40218997",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="baseline", timepoint_days=0, value_type=ValueType.mean,
                              quantity=Q(0.447, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.096,
                              protocol_key="uvb", n_analysed=27, use_in_synthesis=True),
                          OutcomeExtraction(
                              reported_in_pmid="40218997",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="8 weeks", timepoint_days=56, value_type=ValueType.mean,
                              quantity=Q(0.553, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.142,
                              protocol_key="uvb", n_analysed=27, use_in_synthesis=True,
                              comparison="+23.8% vs baseline; placebo unchanged"),
                      ]),
        ArmExtraction(arm_key="placebo", arm_label="Placebo syrup", arm_role=ArmRole.placebo_control,
                      n_allocated=25, n_analysed=25,
                      fitzpatrick_reported="I-III", fitzpatrick_min=1, fitzpatrick_max=3,
                      population_type=PopulationType.healthy_volunteer,
                      intervention=InterventionExtraction(
                          intervention_type=InterventionType.placebo, product_name="Placebo syrup",
                          duration=Q(8, "weeks", "Methods")),
                      outcomes=[
                          OutcomeExtraction(
                              reported_in_pmid="40218997",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="baseline", timepoint_days=0, value_type=ValueType.mean,
                              quantity=Q(0.476, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.119,
                              protocol_key="uvb", n_analysed=25, use_in_synthesis=True),
                          OutcomeExtraction(
                              reported_in_pmid="40218997",
                              outcome_domain=OutcomeDomain.erythema_threshold, outcome_name="MED",
                              timepoint_label="8 weeks", timepoint_days=56, value_type=ValueType.mean,
                              quantity=Q(0.487, "J/cm2", "Results"),
                              dispersion_type=DispersionType.sd, dispersion_value=0.111,
                              protocol_key="uvb", n_analysed=25, use_in_synthesis=True,
                              comparison="minimal, non-significant fluctuation over time"),
                      ]),
    ]))


def main() -> int:
    for t in T:
        (OUT / f"{t.family_key}.json").write_text(t.model_dump_json(indent=2) + "\n")
    print(f"authored {len(T)} antioxidant trial families\n")
    print(f"{'family_key':20s} {'pubs':>4s} {'arms':>4s} {'n':>4s} {'synth':>5s}  confounded")
    for t in T:
        print(f"{t.family_key:20s} {len(t.studies):4d} {len(t.arms):4d} "
              f"{t.n_randomised or '-'!s:>4s} {len(t.synthesis_outcomes()):5d}  {t.is_confounded}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
