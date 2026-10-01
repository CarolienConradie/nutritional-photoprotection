# Data Dictionary

**Generated from the live schema** by `scripts/generate_data_dictionary.py`. Do not edit by
hand — regenerate it. Last generated 2026-10-01 from `db/schema.sql`.

25 tables across three schemas. The authoritative definition is `db/schema.sql`;
this file exists so the schema can be read without reading SQL.

## Reading this document

* **NOT NULL** on a field is a design statement, not an accident. Where Phase 1 found that a
  missing value would make a record scientifically uninterpretable (UV source, erythema
  scoring method), the column is mandatory.
* **CHECK constraints** are listed per table. They encode the data-quality rules from the
  project brief (impossible ages, negative doses, inconsistent units) at the storage layer,
  so a bad value cannot be written even by a buggy loader.

## Schema `lit` — human literature evidence

The core evidence dataset. Every quantitative claim the project makes traces back here.

### `lit.arm_nutrient_exposures`

> Long-format nutrient exposure: measured intake and biomarkers. Replaces the wide fatty_acids/antioxidants tables; those names survive as views at the end of this file.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `exposure_id` | bigint | NOT NULL |  |
| `arm_id` | bigint | NOT NULL |  |
| `nutrient_code` | text | NOT NULL |  |
| `exposure_class` | enum | NOT NULL |  |
| `timepoint_label` | text | NOT NULL |  |
| `timepoint_days` | numeric |  |  |
| `original_value` | numeric |  |  |
| `original_unit` | text |  |  |
| `std_value` | numeric |  |  |
| `std_unit` | text |  |  |
| `conversion_method` | text |  |  |
| `measurement_method` | text |  |  |
| `n_analysed` | integer |  |  |
| `dispersion_type` | enum | NOT NULL |  |
| `dispersion_value` | numeric |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `expo_disp_pairs` — `CHECK ((((dispersion_type = 'none'::ref.dispersion_type) AND (dispersion_value IS NULL)) OR ((dispersion_type <> 'none'::ref.dispersion_type) AND (dispersion_value IS NOT NULL))))`
* `expo_nonneg` — `CHECK (((original_value IS NULL) OR (original_value >= (0)::numeric)))`

### `lit.effect_sizes`

> Computed, never transcribed. Every row records the function, inputs, assumptions and pipeline version that produced it, so the whole table is reproducible from lit.outcomes.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `effect_id` | bigint | NOT NULL |  |
| `trial_family_id` | bigint | NOT NULL |  |
| `comparison_arm_id` | bigint | NOT NULL |  |
| `reference_arm_id` | bigint |  |  |
| `outcome_domain` | enum | NOT NULL |  |
| `outcome_name` | text | NOT NULL |  |
| `measure` | enum | NOT NULL |  |
| `value` | numeric | NOT NULL |  |
| `standard_error` | numeric |  |  |
| `variance` | numeric |  |  |
| `ci_low` | numeric |  |  |
| `ci_high` | numeric |  |  |
| `n_comparison` | integer |  |  |
| `n_reference` | integer |  |  |
| `computation_method` | text | NOT NULL |  |
| `input_outcome_ids` | array | NOT NULL |  |
| `assumptions` | jsonb |  |  |
| `computed_at` | timestamptz | NOT NULL |  |
| `pipeline_version` | text | NOT NULL |  |

**Validation rules:**

* `es_ci_order` — `CHECK (((ci_low IS NULL) OR (ci_high IS NULL) OR (ci_low <= ci_high)))`
* `es_se_nonneg` — `CHECK (((standard_error IS NULL) OR (standard_error >= (0)::numeric)))`

### `lit.intervention_components`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `component_id` | bigint | NOT NULL |  |
| `intervention_id` | bigint | NOT NULL |  |
| `nutrient_code` | text | NOT NULL |  |
| `is_active_ingredient` | boolean | NOT NULL |  |
| `daily_dose_original_value` | numeric |  |  |
| `daily_dose_original_unit` | text |  |  |
| `daily_dose_std_value` | numeric |  |  |
| `daily_dose_std_unit` | text |  |  |
| `conversion_method` | text |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `comp_dose_nonneg` — `CHECK (((daily_dose_original_value IS NULL) OR (daily_dose_original_value >= (0)::numeric)))`
* `comp_std_needs_method` — `CHECK (((daily_dose_std_value IS NULL) OR (conversion_method IS NOT NULL)))`
* `comp_std_nonneg` — `CHECK (((daily_dose_std_value IS NULL) OR (daily_dose_std_value >= (0)::numeric)))`

### `lit.interventions`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `intervention_id` | bigint | NOT NULL |  |
| `arm_id` | bigint | NOT NULL |  |
| `intervention_type` | enum | NOT NULL |  |
| `product_name` | text |  |  |
| `manufacturer` | text |  |  |
| `delivery_format` | text |  |  |
| `duration_value` | numeric |  |  |
| `duration_unit` | text |  |  |
| `duration_days` | numeric |  |  |
| `duration_conversion_method` | text |  |  |
| `compliance_method` | text |  |  |
| `compliance_value` | numeric |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `interv_duration_sane` — `CHECK (((duration_days IS NULL) OR ((duration_days >= (0)::numeric) AND (duration_days <= (3650)::numeric))))`

### `lit.outcomes`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `outcome_id` | bigint | NOT NULL |  |
| `arm_id` | bigint | NOT NULL |  |
| `reported_in_study_id` | bigint | NOT NULL |  |
| `protocol_id` | bigint |  |  |
| `outcome_domain` | enum | NOT NULL |  |
| `outcome_name` | text | NOT NULL |  |
| `timepoint_label` | text | NOT NULL |  |
| `timepoint_days` | numeric |  |  |
| `value_type` | enum | NOT NULL |  |
| `original_value` | numeric |  |  |
| `original_unit` | text |  |  |
| `std_value` | numeric |  |  |
| `std_unit` | text |  |  |
| `conversion_method` | text |  |  |
| `dispersion_type` | enum | NOT NULL |  |
| `dispersion_value` | numeric |  |  |
| `ci_low` | numeric |  |  |
| `ci_high` | numeric |  |  |
| `n_analysed` | integer |  |  |
| `p_value` | numeric |  |  |
| `p_value_operator` | text |  |  |
| `comparison` | text |  |  |
| `use_in_synthesis` | boolean | NOT NULL |  |
| `synthesis_exclusion_reason` | text |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `outcome_ci_order` — `CHECK (((ci_low IS NULL) OR (ci_high IS NULL) OR (ci_low <= ci_high)))`
* `outcome_disp_pairs` — `CHECK ( CASE dispersion_type WHEN 'none'::ref.dispersion_type THEN ((dispersion_value IS NULL) AND (ci_low IS NULL) AND (ci_high IS NULL)) WHEN 'ci95'::ref.dispersion_type THEN ((ci_low IS NOT NULL) AND (ci_high IS NOT NULL)) WHEN 'range'::ref.dispersion_type THEN ((ci_low IS NOT NULL) AND (ci_high IS NOT NULL)) WHEN 'iqr'::ref.dispersion_type THEN ((ci_low IS NOT NULL) AND (ci_high IS NOT NULL)) ELSE (dispersion_value IS NOT NULL) END)`
* `outcome_erythema_needs_protocol` — `CHECK (((outcome_domain <> 'erythema_threshold'::ref.outcome_domain) OR (protocol_id IS NOT NULL)))`
* `outcome_p_op` — `CHECK ((p_value_operator = ANY (ARRAY['='::text, '<'::text, '>'::text, '<='::text, '>='::text])))`
* `outcome_p_sane` — `CHECK (((p_value IS NULL) OR ((p_value >= (0)::numeric) AND (p_value <= (1)::numeric))))`
* `outcome_std_needs_method` — `CHECK (((std_value IS NULL) OR (conversion_method IS NOT NULL)))`
* `outcome_synth_exclusion` — `CHECK ((use_in_synthesis OR (outcome_domain <> 'erythema_threshold'::ref.outcome_domain) OR (synthesis_exclusion_reason IS NOT NULL)))`

### `lit.records`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `record_id` | bigint | NOT NULL |  |
| `pubmed_id` | text |  |  |
| `doi` | text |  |  |
| `pmcid` | text |  |  |
| `title` | text | NOT NULL |  |
| `journal` | text |  |  |
| `pub_year` | integer |  |  |
| `publication_types` | array |  |  |
| `abstract` | text |  |  |
| `retrieval_date` | date | NOT NULL |  |
| `source_url` | text |  |  |

**Validation rules:**

* `records_year_sane` — `CHECK (((pub_year IS NULL) OR ((pub_year >= 1900) AND (pub_year <= 2100))))`

### `lit.rob_assessments`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `rob_id` | bigint | NOT NULL |  |
| `trial_family_id` | bigint | NOT NULL |  |
| `framework` | enum | NOT NULL |  |
| `outcome_domain` | enum | NOT NULL |  |
| `overall_judgement` | enum | NOT NULL |  |
| `assessor` | text | NOT NULL |  |
| `assessed_at` | date | NOT NULL |  |
| `rationale` | text |  |  |

### `lit.rob_domain_judgements`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `rob_id` | bigint | NOT NULL |  |
| `domain_code` | text | NOT NULL |  |
| `judgement` | enum | NOT NULL |  |
| `rationale` | text |  |  |

### `lit.screening_decisions`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `decision_id` | bigint | NOT NULL |  |
| `record_id` | bigint | NOT NULL |  |
| `stage` | enum | NOT NULL |  |
| `decision` | enum | NOT NULL |  |
| `reason_code` | text |  |  |
| `screener` | text | NOT NULL |  |
| `decided_at` | timestamptz | NOT NULL |  |
| `evidence_terms` | jsonb |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `screening_exclusion_needs_reason` — `CHECK (((decision <> 'exclude'::ref.screening_decision) OR (reason_code IS NOT NULL)))`

### `lit.search_queries`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `query_id` | text | NOT NULL |  |
| `source` | text | NOT NULL |  |
| `query_string` | text | NOT NULL |  |
| `executed_at` | timestamptz | NOT NULL |  |
| `total_hits` | integer | NOT NULL |  |
| `retrieved` | integer | NOT NULL |  |
| `truncated` | boolean |  | True when a retmax cap hid results. Phase 1 had three such queries; PRISMA must disclose them. |
| `notes` | text |  |  |

### `lit.search_results`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `query_id` | text | NOT NULL |  |
| `record_id` | bigint | NOT NULL |  |

### `lit.studies`

> One row per PUBLICATION. Several rows may point at one trial_family.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `study_id` | bigint | NOT NULL |  |
| `trial_family_id` | bigint |  |  |
| `record_id` | bigint |  |  |
| `report_role` | enum | NOT NULL |  |
| `title` | text | NOT NULL |  |
| `authors` | array |  |  |
| `pub_year` | integer |  |  |
| `journal` | text |  |  |
| `doi` | text |  |  |
| `pubmed_id` | text |  |  |
| `pmcid` | text |  |  |
| `country` | text |  |  |
| `funding_source` | text |  |  |
| `funding_type` | text |  |  |
| `conflicts_of_interest` | text |  |  |
| `open_access` | boolean | NOT NULL |  |
| `full_text_status` | enum | NOT NULL |  |
| `source_url` | text |  |  |
| `retrieval_date` | date |  |  |
| `notes` | text |  |  |

### `lit.study_arms`

> Arms belong to the TRIAL, not to a publication. This is what prevents double counting.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `arm_id` | bigint | NOT NULL |  |
| `trial_family_id` | bigint | NOT NULL |  |
| `arm_key` | text | NOT NULL |  |
| `arm_label` | text | NOT NULL |  |
| `arm_role` | enum | NOT NULL |  |
| `n_allocated` | integer |  |  |
| `n_analysed` | integer |  |  |
| `n_completed` | integer |  |  |
| `n_male` | integer |  |  |
| `n_female` | integer |  |  |
| `mean_age` | numeric |  |  |
| `sd_age` | numeric |  |  |
| `age_min` | numeric |  |  |
| `age_max` | numeric |  |  |
| `fitzpatrick_reported` | text |  |  |
| `fitzpatrick_min` | smallint |  |  |
| `fitzpatrick_max` | smallint |  |  |
| `population_type` | enum | NOT NULL |  |
| `notes` | text |  |  |

**Validation rules:**

* `arm_age_sane` — `CHECK (((mean_age IS NULL) OR ((mean_age >= (0)::numeric) AND (mean_age <= (120)::numeric))))`
* `arm_analysed_lte` — `CHECK (((n_analysed IS NULL) OR (n_allocated IS NULL) OR (n_analysed <= n_allocated)))`
* `arm_fitz_order` — `CHECK (((fitzpatrick_min IS NULL) OR (fitzpatrick_max IS NULL) OR (fitzpatrick_min <= fitzpatrick_max)))`
* `arm_fitz_sane` — `CHECK (((fitzpatrick_min IS NULL) OR ((fitzpatrick_min >= 1) AND (fitzpatrick_min <= 6))))`
* `arm_n_sane` — `CHECK (((n_allocated IS NULL) OR ((n_allocated >= 1) AND (n_allocated <= 100000))))`
* `arm_sex_sane` — `CHECK (((n_male IS NULL) OR (n_female IS NULL) OR (n_allocated IS NULL) OR ((n_male + n_female) <= n_allocated)))`

### `lit.trial_families`

> One row per actual experiment. Participant counts and sensitivity analyses are keyed here, never on lit.studies, so that companion publications cannot inflate the evidence base.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `trial_family_id` | bigint | NOT NULL |  |
| `family_key` | text | NOT NULL |  |
| `family_label` | text | NOT NULL |  |
| `design` | enum | NOT NULL |  |
| `registry_id` | text |  |  |
| `registry_source` | text |  |  |
| `research_group` | text |  |  |
| `institution` | text |  |  |
| `country` | text |  |  |
| `n_randomised` | integer |  |  |
| `recruitment_year_start` | integer |  |  |
| `recruitment_year_end` | integer |  |  |
| `notes` | text |  |  |
| `created_at` | timestamptz | NOT NULL |  |

**Validation rules:**

* `tf_n_sane` — `CHECK (((n_randomised IS NULL) OR ((n_randomised >= 1) AND (n_randomised <= 100000))))`

### `lit.uv_protocols`

> source_type and erythema_scoring are NOT NULL by design: MED is not comparable across UV sources or scoring methods, so an outcome cannot be stored without declaring both.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `protocol_id` | bigint | NOT NULL |  |
| `trial_family_id` | bigint | NOT NULL |  |
| `protocol_key` | text | NOT NULL |  |
| `source_type` | enum | NOT NULL |  |
| `erythema_scoring` | enum | NOT NULL |  |
| `lamp_model` | text |  |  |
| `wavelength_min_nm` | numeric |  |  |
| `wavelength_max_nm` | numeric |  |  |
| `peak_wavelength_nm` | numeric |  |  |
| `irradiance_value` | numeric |  |  |
| `irradiance_unit` | text |  |  |
| `reading_time_hours` | numeric |  |  |
| `body_site` | text |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `uv_wl_order` — `CHECK (((wavelength_min_nm IS NULL) OR (wavelength_max_nm IS NULL) OR (wavelength_min_nm <= wavelength_max_nm)))`
* `uv_wl_sane` — `CHECK (((wavelength_min_nm IS NULL) OR ((wavelength_min_nm >= (100)::numeric) AND (wavelength_min_nm <= (1000)::numeric))))`

### `lit.value_provenance`

> Field-level provenance. Answers "where exactly did this number come from" for every value in the database, including whether it was read off a figure rather than a table.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `provenance_id` | bigint | NOT NULL |  |
| `entity_table` | text | NOT NULL |  |
| `entity_id` | bigint | NOT NULL |  |
| `field_name` | text | NOT NULL |  |
| `value_class` | enum | NOT NULL |  |
| `source_study_id` | bigint |  |  |
| `source_locator` | text |  |  |
| `extraction_method` | enum | NOT NULL |  |
| `extractor` | text | NOT NULL |  |
| `extraction_date` | date | NOT NULL |  |
| `confidence` | enum | NOT NULL |  |
| `derivation_note` | text |  |  |
| `notes` | text |  |  |

**Validation rules:**

* `prov_derived_needs_note` — `CHECK (((value_class = ANY (ARRAY['reported'::ref.value_class, 'not_reported'::ref.value_class])) OR (derivation_note IS NOT NULL)))`
* `prov_digitised_not_high` — `CHECK (((value_class <> 'digitised_from_figure'::ref.value_class) OR (confidence <> 'high'::ref.confidence)))`

## Schema `mol` — molecular datasets

GEO-derived expression data. Deliberately separate from `lit`: mechanistic evidence provides biological context and is never pooled with clinical outcomes.

### `mol.datasets`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `dataset_id` | bigint | NOT NULL |  |
| `accession` | text | NOT NULL |  |
| `source` | text | NOT NULL |  |
| `title` | text | NOT NULL |  |
| `summary` | text |  |  |
| `organism` | text |  |  |
| `tissue` | text |  |  |
| `cell_type` | text |  |  |
| `in_vivo` | boolean |  |  |
| `uv_source_type` | enum |  |  |
| `wavelength_min_nm` | numeric |  |  |
| `wavelength_max_nm` | numeric |  |  |
| `uv_dose_value` | numeric |  |  |
| `uv_dose_unit` | text |  |  |
| `dose_expressed_in_med` | boolean |  |  |
| `timepoints_hours` | array |  |  |
| `platform` | text |  |  |
| `n_samples` | integer |  |  |
| `has_nutritional_intervention` | boolean | NOT NULL | Phase 1 found exactly one such human in-vivo dataset: GSE86406 (oral vitamin D, sunburn). |
| `nutrient_code` | text |  |  |
| `linked_pubmed_ids` | array |  |  |
| `url` | text |  |  |
| `retrieval_date` | date |  |  |
| `notes` | text |  |  |

### `mol.differential_expression`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `dataset_id` | bigint | NOT NULL |  |
| `contrast` | text | NOT NULL |  |
| `gene_symbol` | text | NOT NULL |  |
| `ensembl_id` | text |  |  |
| `log_fold_change` | numeric |  |  |
| `p_value` | numeric |  |  |
| `adjusted_p_value` | numeric |  |  |
| `base_mean` | numeric |  |  |
| `pipeline_version` | text | NOT NULL |  |

**Validation rules:**

* `de_p_sane` — `CHECK (((p_value IS NULL) OR ((p_value >= (0)::numeric) AND (p_value <= (1)::numeric))))`

### `mol.samples`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `sample_id` | bigint | NOT NULL |  |
| `dataset_id` | bigint | NOT NULL |  |
| `geo_sample_id` | text | NOT NULL |  |
| `condition` | text |  |  |
| `treatment_group` | text |  |  |
| `uv_exposed` | boolean |  |  |
| `timepoint_hours` | numeric |  |  |
| `donor_id` | text |  |  |

## Schema `ref` — controlled vocabularies and reference data

Shared vocabularies, the unit-conversion registry, and the join keys to FoodData Central and NHANES.

### `ref.exclusion_reasons`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `reason_code` | text | NOT NULL |  |
| `label` | text | NOT NULL |  |
| `stage` | enum | NOT NULL |  |
| `description` | text |  |  |

### `ref.food_nutrients`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `fdc_id` | integer | NOT NULL |  |
| `nutrient_code` | text | NOT NULL |  |
| `amount_per_100g` | numeric | NOT NULL |  |
| `unit` | text | NOT NULL |  |

**Validation rules:**

* `food_nutrient_nonneg` — `CHECK ((amount_per_100g >= (0)::numeric))`

### `ref.foods`

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `fdc_id` | integer | NOT NULL |  |
| `description` | text | NOT NULL |  |
| `food_category` | text |  |  |
| `data_source` | text | NOT NULL |  |

### `ref.nutrients`

> Master nutrient vocabulary. Joins the literature dataset to FoodData Central and NHANES.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `nutrient_code` | text | NOT NULL |  |
| `display_name` | text | NOT NULL |  |
| `nutrient_class` | text | NOT NULL |  |
| `canonical_unit` | text | NOT NULL |  |
| `fdc_nutrient_id` | integer |  |  |
| `nhanes_variable` | text |  |  |
| `synonyms` | array |  |  |
| `notes` | text |  |  |

### `ref.population_intake`

> NHANES intake percentiles. Single-day recall understates habitual intake of episodically eaten foods such as oily fish, so p95/p99 for EPA and DHA should be read as a lower bound.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `survey` | text | NOT NULL |  |
| `nutrient_code` | text | NOT NULL |  |
| `unit` | text | NOT NULL |  |
| `n_respondents` | integer | NOT NULL |  |
| `mean` | numeric |  |  |
| `p05` | numeric |  |  |
| `p25` | numeric |  |  |
| `p50` | numeric |  |  |
| `p75` | numeric |  |  |
| `p95` | numeric |  |  |
| `p99` | numeric |  |  |
| `notes` | text |  |  |

### `ref.unit_conversions`

> Explicit conversion registry. Conversions are never applied by inline literals; a value without a matching row here cannot be standardised and stays NULL with a provenance note.

| Column | Type | Constraint | Notes |
|---|---|---|---|
| `from_unit` | text | NOT NULL |  |
| `to_unit` | text | NOT NULL |  |
| `factor` | numeric | NOT NULL |  |
| `quantity_domain` | text | NOT NULL |  |
| `method_note` | text |  |  |

## Enumerated vocabularies

Closed vocabularies are PostgreSQL `ENUM` types in schema `ref`, mirrored in
`src/extraction/schemas.py` so extraction can run offline without a database.

### `ref.arm_role`

`active_intervention`, `placebo_control`, `active_comparator`, `no_treatment_control`, `single_arm_baseline`

### `ref.confidence`

`high`, `medium`, `low`

### `ref.dispersion_type`

`sd`, `se`, `ci95`, `iqr`, `range`, `none`

### `ref.effect_measure`

`mean_difference`, `standardised_mean_difference`, `ratio_of_means`, `percent_change`, `hedges_g`

### `ref.erythema_scoring`

`visual_med_24h`, `visual_med_other_timepoint`, `chromameter_a_star`, `spectrophotometric_erythema_index`, `diffuse_reflectance`, `laser_doppler`, `photographic_grading`, `unclear`

### `ref.exposure_class`

`prescribed_dose`, `dietary_intake`, `erythrocyte_biomarker`, `plasma_biomarker`, `skin_biomarker`

### `ref.extraction_method`

`manual`, `semi_automated`, `api`, `figure_digitiser`, `author_correspondence`

### `ref.extraction_status`

`not_started`, `abstract_only`, `full_text_requested`, `full_text_obtained`, `extracted`, `verified`, `blocked_no_access`

### `ref.intervention_type`

`isolated_supplement`, `multi_component_supplement`, `whole_food`, `botanical_extract`, `whole_diet`, `placebo`, `no_intervention`

### `ref.outcome_domain`

`erythema_threshold`, `erythema_intensity`, `dna_damage`, `inflammatory_mediator`, `oxidative_stress`, `lipid_mediator`, `skin_fatty_acid_composition`, `immune_function`, `gene_expression`, `pigmentation`, `photoaging`, `clinical_lesion`, `other`

### `ref.population_type`

`healthy_volunteer`, `photosensitive_patient`, `transplant_recipient`, `skin_cancer_history`, `dermatological_patient`, `mixed`, `unclear`

### `ref.report_role`

`primary_outcome_report`, `companion_report`, `secondary_analysis`, `conference_abstract`, `erratum`, `protocol`

### `ref.rob_framework`

`rob2`, `robins_i`

### `ref.rob_judgement`

`low`, `some_concerns`, `high`, `moderate`, `serious`, `critical`, `no_information`

### `ref.screening_decision`

`include`, `exclude`, `unclear_pending`

### `ref.screening_stage`

`title_abstract`, `full_text`

### `ref.study_design`

`rct_parallel`, `rct_crossover`, `controlled_non_randomised`, `uncontrolled_before_after`, `case_series`, `cross_sectional`, `prospective_cohort`, `case_control`, `unclear`

### `ref.uv_source_type`

`broadband_uvb`, `narrowband_uvb`, `uva`, `uva1`, `uvc`, `solar_simulated`, `monochromated`, `natural_sunlight`, `unclear`

### `ref.value_class`

`reported`, `derived`, `imputed`, `digitised_from_figure`, `assumed`, `not_reported`

### `ref.value_type`

`mean`, `median`, `mean_change_from_baseline`, `percent_change_from_baseline`, `geometric_mean`, `proportion`, `count`, `ratio`

