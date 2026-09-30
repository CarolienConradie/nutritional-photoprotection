"""Extraction contracts for the NPI evidence database.

These Pydantic models are what an extractor (human, or human-supervised assistant) fills
in per trial. They are deliberately *stricter* than the database in the places where the
database cannot help:

  * the DB can enforce "a standardised value declares a conversion method";
    only this layer can check "the stated percent change matches the stated pre/post values".
  * the DB can enforce "n_analysed <= n_allocated" per arm;
    only this layer can check "the arms sum to the trial's randomised total".

Every scalar that came off a page is wrapped in `Quantity`, which cannot be constructed
without provenance. That is the mechanism by which "where did this number come from" is
answerable for every value in the project rather than most of them.
"""
from __future__ import annotations

import datetime as _dt
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# --------------------------------------------------------------------------- vocabularies
# These mirror the PostgreSQL ENUM types in db/schema.sql. They are duplicated rather than
# reflected so that extraction can run offline, against a JSON file, with no database.

class ValueClass(str, Enum):
    reported = "reported"
    derived = "derived"
    imputed = "imputed"
    digitised_from_figure = "digitised_from_figure"
    assumed = "assumed"
    not_reported = "not_reported"


class Confidence(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class ExtractionMethod(str, Enum):
    manual = "manual"
    semi_automated = "semi_automated"
    api = "api"
    figure_digitiser = "figure_digitiser"
    author_correspondence = "author_correspondence"


class ReportRole(str, Enum):
    primary_outcome_report = "primary_outcome_report"
    companion_report = "companion_report"
    secondary_analysis = "secondary_analysis"
    conference_abstract = "conference_abstract"
    erratum = "erratum"
    protocol = "protocol"


class StudyDesign(str, Enum):
    rct_parallel = "rct_parallel"
    rct_crossover = "rct_crossover"
    controlled_non_randomised = "controlled_non_randomised"
    uncontrolled_before_after = "uncontrolled_before_after"
    case_series = "case_series"
    cross_sectional = "cross_sectional"
    prospective_cohort = "prospective_cohort"
    case_control = "case_control"
    unclear = "unclear"


class ArmRole(str, Enum):
    active_intervention = "active_intervention"
    placebo_control = "placebo_control"
    active_comparator = "active_comparator"
    no_treatment_control = "no_treatment_control"
    single_arm_baseline = "single_arm_baseline"


class PopulationType(str, Enum):
    healthy_volunteer = "healthy_volunteer"
    photosensitive_patient = "photosensitive_patient"
    transplant_recipient = "transplant_recipient"
    skin_cancer_history = "skin_cancer_history"
    dermatological_patient = "dermatological_patient"
    mixed = "mixed"
    unclear = "unclear"


class UvSourceType(str, Enum):
    broadband_uvb = "broadband_uvb"
    narrowband_uvb = "narrowband_uvb"
    uva = "uva"
    uva1 = "uva1"
    uvc = "uvc"
    solar_simulated = "solar_simulated"
    monochromated = "monochromated"
    natural_sunlight = "natural_sunlight"
    unclear = "unclear"


class ErythemaScoring(str, Enum):
    visual_med_24h = "visual_med_24h"
    visual_med_other_timepoint = "visual_med_other_timepoint"
    chromameter_a_star = "chromameter_a_star"
    spectrophotometric_erythema_index = "spectrophotometric_erythema_index"
    diffuse_reflectance = "diffuse_reflectance"
    laser_doppler = "laser_doppler"
    photographic_grading = "photographic_grading"
    unclear = "unclear"


class OutcomeDomain(str, Enum):
    erythema_threshold = "erythema_threshold"
    erythema_intensity = "erythema_intensity"
    dna_damage = "dna_damage"
    inflammatory_mediator = "inflammatory_mediator"
    oxidative_stress = "oxidative_stress"
    lipid_mediator = "lipid_mediator"
    skin_fatty_acid_composition = "skin_fatty_acid_composition"
    immune_function = "immune_function"
    gene_expression = "gene_expression"
    pigmentation = "pigmentation"
    photoaging = "photoaging"
    clinical_lesion = "clinical_lesion"
    other = "other"


class ValueType(str, Enum):
    mean = "mean"
    median = "median"
    mean_change_from_baseline = "mean_change_from_baseline"
    percent_change_from_baseline = "percent_change_from_baseline"
    geometric_mean = "geometric_mean"
    proportion = "proportion"
    # Shadows str.count on this str-backed Enum. The literal "count" is the value stored in
    # ref.value_type, so renaming the member would mean a database migration for a typing
    # nicety; nothing here ever calls .count() on a ValueType.
    count = "count"  # type: ignore[assignment]
    ratio = "ratio"


class DispersionType(str, Enum):
    sd = "sd"
    se = "se"
    ci95 = "ci95"
    iqr = "iqr"
    range = "range"
    none = "none"


class InterventionType(str, Enum):
    isolated_supplement = "isolated_supplement"
    multi_component_supplement = "multi_component_supplement"
    whole_food = "whole_food"
    botanical_extract = "botanical_extract"
    whole_diet = "whole_diet"
    placebo = "placebo"
    no_intervention = "no_intervention"


# --------------------------------------------------------------------------- provenance

class Provenance(BaseModel):
    """Where a single value came from. Required on every extracted quantity."""

    model_config = ConfigDict(extra="forbid")

    value_class: ValueClass
    source_locator: str = Field(
        ..., min_length=1,
        description="Exact location: 'Table 2, row 3', 'Figure 2B', 'Abstract', 'Results p.1234'",
    )
    extraction_method: ExtractionMethod = ExtractionMethod.manual
    extractor: str = Field(..., min_length=1)
    extraction_date: _dt.date
    confidence: Confidence
    derivation_note: str | None = Field(
        None,
        description="The arithmetic or assumption, required unless value_class is reported/not_reported",
    )
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Provenance:
        if self.value_class not in (ValueClass.reported, ValueClass.not_reported):
            if not self.derivation_note:
                raise ValueError(
                    f"value_class={self.value_class.value} requires a derivation_note "
                    "explaining how the value was produced"
                )
        if self.value_class is ValueClass.digitised_from_figure and self.confidence is Confidence.high:
            raise ValueError("a value read off a figure cannot be high confidence")
        return self


class Quantity(BaseModel):
    """A number with its unit and its provenance. Cannot exist without provenance."""

    model_config = ConfigDict(extra="forbid")

    value: float | None = None
    unit: str | None = None
    provenance: Provenance

    @model_validator(mode="after")
    def _check(self) -> Quantity:
        if self.value is not None and self.unit is None:
            raise ValueError("a value must carry its original unit")
        if self.value is None and self.provenance.value_class is not ValueClass.not_reported:
            raise ValueError("a missing value must be recorded as value_class='not_reported'")
        return self


# --------------------------------------------------------------------------- components

class InterventionComponent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nutrient_code: str
    is_active_ingredient: bool = True
    daily_dose: Quantity | None = None
    notes: str | None = None


class InterventionExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intervention_type: InterventionType
    product_name: str | None = None
    manufacturer: str | None = None
    delivery_format: str | None = None
    duration: Quantity | None = None
    components: list[InterventionComponent] = Field(default_factory=list)
    compliance_method: str | None = None
    notes: str | None = None

    @property
    def n_active_components(self) -> int:
        return sum(1 for c in self.components if c.is_active_ingredient)

    @property
    def is_confounded(self) -> bool:
        """More than one active ingredient means an effect cannot be attributed to one nutrient."""
        return self.n_active_components > 1

    @model_validator(mode="after")
    def _check(self) -> InterventionExtraction:
        if self.intervention_type is InterventionType.isolated_supplement and self.n_active_components > 1:
            raise ValueError(
                f"intervention_type='isolated_supplement' but {self.n_active_components} active "
                "components were listed; use 'multi_component_supplement'"
            )
        if self.intervention_type not in (InterventionType.placebo, InterventionType.no_intervention):
            if not self.components:
                raise ValueError("a non-placebo intervention must list at least one component")
        codes = [c.nutrient_code for c in self.components]
        if len(codes) != len(set(codes)):
            raise ValueError(f"duplicate nutrient_code in components: {codes}")
        return self


class UvProtocolExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    protocol_key: str
    source_type: UvSourceType
    erythema_scoring: ErythemaScoring
    lamp_model: str | None = None
    wavelength_min_nm: float | None = None
    wavelength_max_nm: float | None = None
    peak_wavelength_nm: float | None = None
    irradiance: Quantity | None = None
    reading_time_hours: float | None = None
    body_site: str | None = None

    @model_validator(mode="after")
    def _check(self) -> UvProtocolExtraction:
        lo, hi = self.wavelength_min_nm, self.wavelength_max_nm
        if lo is not None and hi is not None and lo > hi:
            raise ValueError(f"wavelength_min_nm ({lo}) exceeds wavelength_max_nm ({hi})")
        for w in (lo, hi, self.peak_wavelength_nm):
            if w is not None and not (100 <= w <= 1000):
                raise ValueError(f"wavelength {w} nm is outside the plausible 100-1000 nm range")
        return self


class OutcomeExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reported_in_pmid: str
    outcome_domain: OutcomeDomain
    outcome_name: str
    timepoint_label: str
    timepoint_days: float | None = None
    value_type: ValueType
    quantity: Quantity
    dispersion_type: DispersionType = DispersionType.none
    dispersion_value: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    n_analysed: int | None = None
    p_value: float | None = None
    p_value_operator: Literal["=", "<", ">", "<=", ">="] = "="
    comparison: str | None = None
    protocol_key: str | None = None
    use_in_synthesis: bool = False
    synthesis_exclusion_reason: str | None = None

    @model_validator(mode="after")
    def _check(self) -> OutcomeExtraction:
        if self.outcome_domain is OutcomeDomain.erythema_threshold and not self.protocol_key:
            raise ValueError(
                "an erythema_threshold outcome must reference a uv protocol; MED is not "
                "interpretable without the UV source and erythema scoring method"
            )
        if self.dispersion_type is DispersionType.none:
            if self.dispersion_value is not None:
                raise ValueError("dispersion_type='none' but a dispersion_value was given")
        elif self.dispersion_type in (DispersionType.ci95, DispersionType.range,
                                     DispersionType.iqr):
            if self.ci_low is None or self.ci_high is None:
                raise ValueError(
                    f"dispersion_type='{self.dispersion_type.value}' requires ci_low and ci_high"
                )
        elif self.dispersion_value is None:
            raise ValueError(
                f"dispersion_type='{self.dispersion_type.value}' requires a dispersion_value"
            )

        if self.ci_low is not None and self.ci_high is not None and self.ci_low > self.ci_high:
            raise ValueError(f"ci_low ({self.ci_low}) exceeds ci_high ({self.ci_high})")
        if self.p_value is not None and not (0.0 <= self.p_value <= 1.0):
            raise ValueError(f"p_value {self.p_value} is outside [0, 1]")
        if not self.use_in_synthesis and self.outcome_domain is OutcomeDomain.erythema_threshold:
            if not self.synthesis_exclusion_reason:
                raise ValueError(
                    "an erythema_threshold outcome left out of the synthesis must record why"
                )
        if self.dispersion_type is DispersionType.sd and self.dispersion_value is not None:
            if self.dispersion_value < 0:
                raise ValueError("standard deviation cannot be negative")
        return self


class ArmExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arm_key: str
    arm_label: str
    arm_role: ArmRole
    population_type: PopulationType = PopulationType.unclear
    n_allocated: int | None = None
    n_analysed: int | None = None
    n_male: int | None = None
    n_female: int | None = None
    mean_age: float | None = None
    sd_age: float | None = None
    fitzpatrick_reported: str | None = None
    fitzpatrick_min: int | None = Field(None, ge=1, le=6)
    fitzpatrick_max: int | None = Field(None, ge=1, le=6)
    intervention: InterventionExtraction | None = None
    outcomes: list[OutcomeExtraction] = Field(default_factory=list)
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> ArmExtraction:
        if self.n_allocated is not None and self.n_analysed is not None:
            if self.n_analysed > self.n_allocated:
                raise ValueError(
                    f"n_analysed ({self.n_analysed}) exceeds n_allocated ({self.n_allocated})"
                )
        if self.n_male is not None and self.n_female is not None and self.n_allocated is not None:
            if self.n_male + self.n_female > self.n_allocated:
                raise ValueError("n_male + n_female exceeds n_allocated")
        if self.fitzpatrick_min is not None and self.fitzpatrick_max is not None:
            if self.fitzpatrick_min > self.fitzpatrick_max:
                raise ValueError("fitzpatrick_min exceeds fitzpatrick_max")
        if self.mean_age is not None and not (0 < self.mean_age < 120):
            raise ValueError(f"implausible mean_age {self.mean_age}")
        self._check_percent_change_consistency()
        return self

    def _check_percent_change_consistency(self, tolerance: float = 0.05) -> None:
        """A reported percent change must agree with the reported pre/post means."""
        by_name: dict[str, list[OutcomeExtraction]] = {}
        for o in self.outcomes:
            by_name.setdefault(o.outcome_name, []).append(o)
        for name, group in by_name.items():
            pct = [o for o in group if o.value_type is ValueType.percent_change_from_baseline]
            means = {o.timepoint_label: o for o in group if o.value_type is ValueType.mean}
            baseline = means.get("baseline")
            if not pct or baseline is None or not baseline.quantity.value:
                continue
            for p in pct:
                post = means.get(p.timepoint_label)
                if post is None or post.quantity.value is None or p.quantity.value is None:
                    continue
                implied = (post.quantity.value - baseline.quantity.value) / baseline.quantity.value * 100
                if abs(implied - p.quantity.value) > max(tolerance * abs(implied), 1.0):
                    raise ValueError(
                        f"outcome '{name}' at '{p.timepoint_label}': reported percent change "
                        f"{p.quantity.value:.1f}% is inconsistent with means "
                        f"{baseline.quantity.value} -> {post.quantity.value} (implies {implied:.1f}%)"
                    )


class StudyReference(BaseModel):
    """A publication reporting on the trial."""

    model_config = ConfigDict(extra="forbid")

    pubmed_id: str
    report_role: ReportRole
    title: str
    pub_year: int | None = Field(None, ge=1900, le=2100)
    journal: str | None = None
    doi: str | None = None
    pmcid: str | None = None
    open_access: bool = False
    funding_source: str | None = None
    conflicts_of_interest: str | None = None


class TrialFamilyExtraction(BaseModel):
    """One real experiment, and every publication that reports it.

    This is the unit of extraction. Extracting per-publication is what produced the
    double-counting risk identified in Phase 1.
    """

    model_config = ConfigDict(extra="forbid")

    family_key: str = Field(
        ..., pattern=r"^[a-z0-9]+_[0-9]{4}$",
        description="lowercase author_year, e.g. 'rhodes_2003'",
    )
    family_label: str
    design: StudyDesign
    research_group: str | None = None
    institution: str | None = None
    country: str | None = None
    registry_id: str | None = None
    n_randomised: int | None = Field(None, ge=1, le=100000)
    studies: list[StudyReference] = Field(..., min_length=1)
    arms: list[ArmExtraction] = Field(..., min_length=1)
    uv_protocols: list[UvProtocolExtraction] = Field(default_factory=list)
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> TrialFamilyExtraction:
        primaries = [s for s in self.studies if s.report_role is ReportRole.primary_outcome_report]
        if len(primaries) != 1:
            raise ValueError(
                f"a trial family needs exactly one primary_outcome_report, found {len(primaries)}"
            )

        pmids = [s.pubmed_id for s in self.studies]
        if len(pmids) != len(set(pmids)):
            raise ValueError(f"duplicate pubmed_id within trial family: {pmids}")

        arm_keys = [a.arm_key for a in self.arms]
        if len(arm_keys) != len(set(arm_keys)):
            raise ValueError(f"duplicate arm_key: {arm_keys}")

        known = set(pmids)
        for a in self.arms:
            for o in a.outcomes:
                if o.reported_in_pmid not in known:
                    raise ValueError(
                        f"arm '{a.arm_key}' outcome '{o.outcome_name}' cites PMID "
                        f"{o.reported_in_pmid}, which is not a publication of this trial "
                        f"{sorted(known)}"
                    )

        protocol_keys = {p.protocol_key for p in self.uv_protocols}
        for a in self.arms:
            for o in a.outcomes:
                if o.protocol_key and o.protocol_key not in protocol_keys:
                    raise ValueError(
                        f"outcome '{o.outcome_name}' references unknown protocol_key "
                        f"'{o.protocol_key}'; declared: {sorted(protocol_keys)}"
                    )

        # THE anti-double-counting rule, enforced before the data ever reaches the database.
        seen: set[tuple[str, str, str, str]] = set()
        for a in self.arms:
            for o in a.outcomes:
                if not o.use_in_synthesis:
                    continue
                key = (a.arm_key, o.outcome_domain.value, o.outcome_name, o.timepoint_label)
                if key in seen:
                    raise ValueError(
                        "two outcomes flagged use_in_synthesis for the same arm/measure/timepoint "
                        f"{key}; companion publications must not both enter the synthesis set"
                    )
                seen.add(key)

        allocated = [a.n_allocated for a in self.arms if a.n_allocated is not None]
        if self.n_randomised is not None and len(allocated) == len(self.arms):
            if sum(allocated) != self.n_randomised:
                raise ValueError(
                    f"arm allocations sum to {sum(allocated)} but n_randomised is "
                    f"{self.n_randomised}; reconcile before extraction is accepted"
                )

        controlled = {StudyDesign.rct_parallel, StudyDesign.rct_crossover,
                      StudyDesign.controlled_non_randomised}
        if self.design in controlled:
            roles = {a.arm_role for a in self.arms}
            if not roles & {ArmRole.placebo_control, ArmRole.active_comparator,
                            ArmRole.no_treatment_control}:
                raise ValueError(
                    f"design='{self.design.value}' but no control or comparator arm is present"
                )
        return self

    @property
    def is_confounded(self) -> bool:
        return any(a.intervention.is_confounded for a in self.arms if a.intervention)

    def synthesis_outcomes(self) -> list[tuple[str, OutcomeExtraction]]:
        return [(a.arm_key, o) for a in self.arms for o in a.outcomes if o.use_in_synthesis]
