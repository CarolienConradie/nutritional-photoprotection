"""Validation guarantees of the extraction contract.

Each test encodes a real extraction error that Phase 1 showed is easy to make.
"""
import datetime as dt

import pytest
from pydantic import ValidationError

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

TODAY = dt.date(2026, 8, 19)


def prov(value_class=ValueClass.reported, confidence=Confidence.medium, note=None,
         locator="Abstract", method=ExtractionMethod.manual):
    return Provenance(value_class=value_class, source_locator=locator,
                      extraction_method=method, extractor="tester",
                      extraction_date=TODAY, confidence=confidence, derivation_note=note)


def qty(value, unit="mJ/cm2", **kw):
    return Quantity(value=value, unit=unit, provenance=prov(**kw))


def med(name="MED", timepoint="baseline", value=36.0, vt=ValueType.mean, pmid="12771037",
        synthesis=True, disp=DispersionType.sd, disp_value=10.0, reason=None):
    return OutcomeExtraction(
        reported_in_pmid=pmid, outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name=name, timepoint_label=timepoint, value_type=vt, quantity=qty(value),
        dispersion_type=disp, dispersion_value=disp_value, protocol_key="ssr_med",
        use_in_synthesis=synthesis, synthesis_exclusion_reason=reason)


PROTOCOL = UvProtocolExtraction(protocol_key="ssr_med", source_type=UvSourceType.solar_simulated,
                                erythema_scoring=ErythemaScoring.visual_med_24h,
                                reading_time_hours=24)

EPA_INT = InterventionExtraction(
    intervention_type=InterventionType.isolated_supplement, product_name="Purified EPA",
    components=[InterventionComponent(nutrient_code="EPA", daily_dose=qty(4.0, "g/day"))])

OA_INT = InterventionExtraction(
    intervention_type=InterventionType.isolated_supplement, product_name="Oleic acid",
    components=[InterventionComponent(nutrient_code="OA", daily_dose=qty(4.0, "g/day"))])


def rhodes_2003(**overrides):
    kwargs = {
        "family_key": "rhodes_2003", "family_label": "EPA 4 g/day vs oleic acid",
        "design": StudyDesign.rct_parallel, "research_group": "Rhodes / Manchester", "n_randomised": 42,
        "studies": [
            StudyReference(pubmed_id="12771037", report_role=ReportRole.primary_outcome_report,
                           title="Effect of EPA on UVR-related cancer risk", pub_year=2003),
            StudyReference(pubmed_id="15362934", report_role=ReportRole.companion_report,
                           title="Influence of EPA on UVB generation of PGE2", pub_year=2004),
        ],
        "uv_protocols": [PROTOCOL],
        "arms": [
            ArmExtraction(arm_key="epa_4g", arm_label="EPA 4 g/day",
                          arm_role=ArmRole.active_intervention, n_allocated=21, n_analysed=21,
                          population_type=PopulationType.healthy_volunteer, intervention=EPA_INT,
                          outcomes=[med(), med(timepoint="3 months", value=49.0, disp_value=16.0)]),
            ArmExtraction(arm_key="oleic_4g", arm_label="Oleic acid 4 g/day",
                          arm_role=ArmRole.active_comparator, n_allocated=21, n_analysed=21,
                          population_type=PopulationType.healthy_volunteer, intervention=OA_INT),
        ],
    }
    kwargs.update(overrides)
    return TrialFamilyExtraction(**kwargs)


# ------------------------------------------------------------------ happy path

def test_real_trial_validates():
    t = rhodes_2003()
    assert t.n_randomised == 42
    assert len(t.studies) == 2
    assert len(t.synthesis_outcomes()) == 2
    assert t.is_confounded is False


# ------------------------------------------------------------------ provenance

def test_derived_value_requires_derivation_note():
    with pytest.raises(ValidationError, match="requires a derivation_note"):
        prov(value_class=ValueClass.derived)


def test_digitised_value_cannot_be_high_confidence():
    with pytest.raises(ValidationError, match="cannot be high confidence"):
        prov(value_class=ValueClass.digitised_from_figure, confidence=Confidence.high,
             note="read from Figure 2B")


def test_quantity_requires_a_unit():
    with pytest.raises(ValidationError, match="must carry its original unit"):
        Quantity(value=36.0, unit=None, provenance=prov())


def test_missing_value_must_be_marked_not_reported():
    with pytest.raises(ValidationError, match="not_reported"):
        Quantity(value=None, unit=None, provenance=prov())
    Quantity(value=None, unit=None, provenance=prov(value_class=ValueClass.not_reported))


# ------------------------------------------------------------------ double counting

def test_two_synthesis_rows_for_same_measure_rejected():
    """The companion 2004 paper repeating the same MED must not also enter the synthesis."""
    dup = med(timepoint="3 months", value=49.0, disp_value=16.0, pmid="15362934")
    with pytest.raises(ValidationError, match="companion publications must not both enter"):
        rhodes_2003(arms=[
            ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                          n_allocated=21, intervention=EPA_INT,
                          outcomes=[med(timepoint="3 months", value=49.0, disp_value=16.0), dup]),
            ArmExtraction(arm_key="oleic_4g", arm_label="OA", arm_role=ArmRole.active_comparator,
                          n_allocated=21, intervention=OA_INT),
        ])


def test_companion_value_allowed_when_not_flagged_for_synthesis():
    ok = med(timepoint="3 months", value=49.0, disp_value=16.0, pmid="15362934",
             synthesis=False, reason="companion publication of rhodes_2003")
    t = rhodes_2003(arms=[
        ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                      n_allocated=21, intervention=EPA_INT,
                      outcomes=[med(timepoint="3 months", value=49.0, disp_value=16.0), ok]),
        ArmExtraction(arm_key="oleic_4g", arm_label="OA", arm_role=ArmRole.active_comparator,
                      n_allocated=21, intervention=OA_INT),
    ])
    assert len(t.synthesis_outcomes()) == 1


def test_exactly_one_primary_report_required():
    with pytest.raises(ValidationError, match="exactly one primary_outcome_report"):
        rhodes_2003(studies=[
            StudyReference(pubmed_id="12771037", report_role=ReportRole.primary_outcome_report, title="a"),
            StudyReference(pubmed_id="15362934", report_role=ReportRole.primary_outcome_report, title="b"),
        ])


def test_outcome_must_cite_a_publication_of_this_trial():
    with pytest.raises(ValidationError, match="not a publication of this trial"):
        rhodes_2003(arms=[
            ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                          n_allocated=21, intervention=EPA_INT, outcomes=[med(pmid="99999999")]),
            ArmExtraction(arm_key="oleic_4g", arm_label="OA", arm_role=ArmRole.active_comparator,
                          n_allocated=21, intervention=OA_INT),
        ])


# ------------------------------------------------------------------ outcome integrity

def test_erythema_outcome_requires_a_uv_protocol():
    with pytest.raises(ValidationError, match="must reference a uv protocol"):
        OutcomeExtraction(reported_in_pmid="12771037",
                          outcome_domain=OutcomeDomain.erythema_threshold,
                          outcome_name="MED", timepoint_label="baseline", value_type=ValueType.mean,
                          quantity=qty(36.0), dispersion_type=DispersionType.sd,
                          dispersion_value=10.0, use_in_synthesis=True)


def test_outcome_referencing_unknown_protocol_rejected():
    bad = med().model_copy(update={"protocol_key": "does_not_exist"})
    with pytest.raises(ValidationError, match="unknown protocol_key"):
        rhodes_2003(arms=[
            ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                          n_allocated=21, intervention=EPA_INT, outcomes=[bad]),
            ArmExtraction(arm_key="oleic_4g", arm_label="OA", arm_role=ArmRole.active_comparator,
                          n_allocated=21, intervention=OA_INT),
        ])


def test_dispersion_type_requires_matching_value():
    with pytest.raises(ValidationError, match="requires a dispersion_value"):
        med(disp=DispersionType.sd, disp_value=None)


def test_ci_dispersion_requires_bounds():
    with pytest.raises(ValidationError, match="requires ci_low and ci_high"):
        med(disp=DispersionType.ci95, disp_value=None)


def test_erythema_outcome_excluded_from_synthesis_must_say_why():
    with pytest.raises(ValidationError, match="left out of the synthesis must record why"):
        med(synthesis=False, reason=None)


def test_percent_change_must_agree_with_reported_means():
    """36 -> 49 mJ/cm2 is +36%, not +84%. A transcription slip like this is silent otherwise."""
    pct = OutcomeExtraction(
        reported_in_pmid="12771037", outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name="MED", timepoint_label="3 months",
        value_type=ValueType.percent_change_from_baseline,
        quantity=qty(84.0, "%"), protocol_key="ssr_med", use_in_synthesis=False,
        synthesis_exclusion_reason="derived")
    with pytest.raises(ValidationError, match="inconsistent with means"):
        ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                      outcomes=[med(), med(timepoint="3 months", value=49.0, disp_value=16.0), pct])


def test_correct_percent_change_accepted():
    pct = OutcomeExtraction(
        reported_in_pmid="12771037", outcome_domain=OutcomeDomain.erythema_threshold,
        outcome_name="MED", timepoint_label="3 months",
        value_type=ValueType.percent_change_from_baseline,
        quantity=qty(36.1, "%"), protocol_key="ssr_med", use_in_synthesis=False,
        synthesis_exclusion_reason="derived")
    arm = ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                        outcomes=[med(), med(timepoint="3 months", value=49.0, disp_value=16.0), pct])
    assert len(arm.outcomes) == 3


# ------------------------------------------------------------------ interventions

def test_isolated_supplement_cannot_have_multiple_actives():
    """The Bend Skincare pattern must be typed honestly."""
    with pytest.raises(ValidationError, match="use 'multi_component_supplement'"):
        InterventionExtraction(
            intervention_type=InterventionType.isolated_supplement,
            components=[InterventionComponent(nutrient_code="EPA", daily_dose=qty(1.0, "g/day")),
                        InterventionComponent(nutrient_code="LUTEIN", daily_dose=qty(0.005, "g/day"))])


def test_multi_component_supplement_is_flagged_confounded():
    bend = InterventionExtraction(
        intervention_type=InterventionType.multi_component_supplement,
        product_name="Bend Skincare Anti-Aging Formula",
        components=[InterventionComponent(nutrient_code=c, daily_dose=qty(d, "g/day"))
                    for c, d in [("EPA", 1.0), ("DHA", 0.4), ("GLA", 0.12),
                                 ("LUTEIN", 0.005), ("VIT_D", 0.000025)]])
    assert bend.n_active_components == 5
    assert bend.is_confounded is True


def test_duplicate_nutrient_component_rejected():
    with pytest.raises(ValidationError, match="duplicate nutrient_code"):
        InterventionExtraction(
            intervention_type=InterventionType.multi_component_supplement,
            components=[InterventionComponent(nutrient_code="EPA", daily_dose=qty(1.0, "g/day")),
                        InterventionComponent(nutrient_code="EPA", daily_dose=qty(2.0, "g/day"))])


def test_non_placebo_intervention_needs_components():
    with pytest.raises(ValidationError, match="must list at least one component"):
        InterventionExtraction(intervention_type=InterventionType.whole_food, product_name="x")


# ------------------------------------------------------------------ arms and reconciliation

def test_arm_allocations_must_reconcile_with_trial_total():
    with pytest.raises(ValidationError, match="but n_randomised is"):
        rhodes_2003(n_randomised=100)


def test_analysed_cannot_exceed_allocated():
    with pytest.raises(ValidationError, match="exceeds n_allocated"):
        ArmExtraction(arm_key="x", arm_label="x", arm_role=ArmRole.active_intervention,
                      n_allocated=10, n_analysed=20)


def test_controlled_design_requires_a_comparator_arm():
    with pytest.raises(ValidationError, match="no control or comparator arm"):
        rhodes_2003(n_randomised=21, arms=[
            ArmExtraction(arm_key="epa_4g", arm_label="EPA", arm_role=ArmRole.active_intervention,
                          n_allocated=21, intervention=EPA_INT, outcomes=[med()])])


def test_uncontrolled_before_after_needs_no_comparator():
    """Rhodes 1994 was a single-arm design; the schema must permit it and type it honestly."""
    t = TrialFamilyExtraction(
        family_key="rhodes_1994", family_label="Fish oil 10 g/day, open label",
        design=StudyDesign.uncontrolled_before_after, n_randomised=15,
        studies=[StudyReference(pubmed_id="8040603",
                                report_role=ReportRole.primary_outcome_report,
                                title="Dietary fish-oil supplementation", pub_year=1994)],
        uv_protocols=[UvProtocolExtraction(protocol_key="uvb",
                                           source_type=UvSourceType.broadband_uvb,
                                           erythema_scoring=ErythemaScoring.visual_med_24h)],
        arms=[ArmExtraction(arm_key="fish_oil", arm_label="Fish oil 10 g/day",
                            arm_role=ArmRole.single_arm_baseline, n_allocated=15,
                            outcomes=[OutcomeExtraction(
                                reported_in_pmid="8040603",
                                outcome_domain=OutcomeDomain.erythema_threshold,
                                outcome_name="MED", timepoint_label="baseline",
                                value_type=ValueType.mean, quantity=qty(18.9),
                                dispersion_type=DispersionType.sd, dispersion_value=13.9,
                                protocol_key="uvb", use_in_synthesis=True)])])
    assert t.design is StudyDesign.uncontrolled_before_after
    assert len(t.synthesis_outcomes()) == 1


def test_invalid_family_key_rejected():
    with pytest.raises(ValidationError):
        rhodes_2003(family_key="Rhodes2003")


def test_wavelength_range_must_be_ordered():
    with pytest.raises(ValidationError, match="exceeds wavelength_max_nm"):
        UvProtocolExtraction(protocol_key="p", source_type=UvSourceType.uva,
                             erythema_scoring=ErythemaScoring.visual_med_24h,
                             wavelength_min_nm=400, wavelength_max_nm=320)


def test_unknown_field_rejected():
    """extra='forbid' stops silent data loss from a mistyped column name."""
    with pytest.raises(ValidationError):
        ArmExtraction(arm_key="x", arm_label="x", arm_role=ArmRole.active_intervention,
                      baseline_MED=36)
