-- =====================================================================================
-- Nutritional Photoprotection Intelligence (NPI) -- canonical schema
-- Target: PostgreSQL 14+
--
-- Design notes that differ from the initial project outline, and why:
--
-- 1. trial_families sits ABOVE studies. A "study" here means a PUBLICATION; a
--    trial_family means the actual experiment. Phase 1 found five publications that
--    are really two trials (PMIDs 23364005/24311515/27572109 = one 79-person trial;
--    12771037/15362934 = one 42-person trial). Without this split the omega-3
--    evidence base roughly doubles on paper.
--
-- 2. study_arms hang off trial_families, NOT off studies. An arm is a property of the
--    experiment, not of the paper describing it. Each outcome row then records which
--    publication reported it (outcomes.reported_in_study_id). The 79 participants of
--    pilkington_2013 therefore exist exactly once, while three papers each contribute
--    their own distinct outcome rows.
--
-- 3. The outlined wide tables `fatty_acids` and `antioxidants` are replaced by one long
--    table, arm_nutrient_exposures, plus intervention_components. Rationale: the wide
--    shape is ~90% NULL in practice, needs a migration for every new nutrient, and
--    cannot represent a multi-ingredient supplement at all -- which is exactly the
--    Bend Skincare confound (PMID 28884844: EPA+DHA, GLA, lutein, zeaxanthin, vit D3).
--    Backward-compatible VIEWS named fatty_acids and antioxidants are provided at the
--    bottom of this file so the outlined consumers still work.
--
-- 4. Reported / derived / imputed values are never mixed. Reported values live in
--    `outcomes`; computed effect sizes live in `effect_sizes`; and every single field
--    carries a row in `value_provenance` classifying it.
--
-- 5. uv_protocols.erythema_scoring_method and .source_type are NOT NULL. Phase 1 found
--    the same research group switching between visual MED and spectrophotometric
--    haemoglobin index between publications; pooling across those silently is a
--    correctness bug, so the schema refuses to store an outcome without them.
-- =====================================================================================

DROP SCHEMA IF EXISTS lit CASCADE;
DROP SCHEMA IF EXISTS mol CASCADE;
DROP SCHEMA IF EXISTS ref CASCADE;

CREATE SCHEMA lit;   -- human literature evidence (the core)
CREATE SCHEMA mol;   -- molecular / GEO datasets
CREATE SCHEMA ref;   -- controlled vocabularies and external reference data

-- =====================================================================================
-- CONTROLLED VOCABULARIES
-- =====================================================================================

CREATE TYPE ref.value_class AS ENUM (
    'reported',              -- stated directly in the source
    'derived',               -- arithmetic on reported values (SD from SE, change from pre/post)
    'imputed',               -- filled from an assumption or borrowed from similar studies
    'digitised_from_figure', -- read off a plot
    'assumed',               -- convention applied (e.g. assumed 24 h reading)
    'not_reported'           -- explicitly absent in the source
);

-- NOTE ON ORDERING: PostgreSQL orders an enum by declaration order, so on this type
-- 'high' < 'medium' < 'low'. ORDER BY confidence therefore sorts most-confident first,
-- and `confidence > 'medium'` means LESS confident, not more. Nothing currently sorts or
-- compares on this column; anything that starts to should say which it means.
CREATE TYPE ref.confidence AS ENUM ('high', 'medium', 'low');

CREATE TYPE ref.extraction_method AS ENUM (
    'manual', 'semi_automated', 'api', 'figure_digitiser', 'author_correspondence'
);

CREATE TYPE ref.report_role AS ENUM (
    'primary_outcome_report',  -- the paper the trial is normally cited as
    'companion_report',        -- same trial, different outcome domain
    'secondary_analysis',      -- later re-analysis of the same data
    'conference_abstract',
    'erratum',
    'protocol'
);

CREATE TYPE ref.study_design AS ENUM (
    'rct_parallel', 'rct_crossover', 'controlled_non_randomised',
    'uncontrolled_before_after', 'case_series', 'cross_sectional',
    'prospective_cohort', 'case_control', 'unclear'
);

CREATE TYPE ref.arm_role AS ENUM (
    'active_intervention', 'placebo_control', 'active_comparator',
    'no_treatment_control', 'single_arm_baseline'
);

-- Phase 1 finding: two of the omega-3 MED studies used photosensitive patients rather
-- than healthy volunteers. That is an indirectness judgement, so it must be a field.
CREATE TYPE ref.population_type AS ENUM (
    'healthy_volunteer', 'photosensitive_patient', 'transplant_recipient',
    'skin_cancer_history', 'dermatological_patient', 'mixed', 'unclear'
);

CREATE TYPE ref.intervention_type AS ENUM (
    'isolated_supplement',   -- purified single compound (EPA ethyl ester)
    'multi_component_supplement',
    'whole_food',            -- tomato paste, almonds, cocoa
    'botanical_extract',
    'whole_diet',            -- low-fat diet trials
    'placebo', 'no_intervention'
);

CREATE TYPE ref.uv_source_type AS ENUM (
    'broadband_uvb', 'narrowband_uvb', 'uva', 'uva1', 'uvc',
    'solar_simulated', 'monochromated', 'natural_sunlight', 'unclear'
);

-- Never pool across these silently.
CREATE TYPE ref.erythema_scoring AS ENUM (
    'visual_med_24h', 'visual_med_other_timepoint', 'chromameter_a_star',
    'spectrophotometric_erythema_index', 'diffuse_reflectance',
    'laser_doppler', 'photographic_grading', 'unclear'
);

CREATE TYPE ref.outcome_domain AS ENUM (
    'erythema_threshold',     -- MED and equivalents  <- primary
    'erythema_intensity',
    'dna_damage',             -- CPDs, p53, comet assay
    'inflammatory_mediator',  -- PGE2, cytokines
    'oxidative_stress',
    'lipid_mediator',
    'skin_fatty_acid_composition',
    'immune_function',        -- contact hypersensitivity, Langerhans cells
    'gene_expression',
    'pigmentation', 'photoaging', 'clinical_lesion', 'other'
);

CREATE TYPE ref.value_type AS ENUM (
    'mean', 'median', 'mean_change_from_baseline', 'percent_change_from_baseline',
    'geometric_mean', 'proportion', 'count', 'ratio'
);

CREATE TYPE ref.dispersion_type AS ENUM ('sd', 'se', 'ci95', 'iqr', 'range', 'none');

CREATE TYPE ref.effect_measure AS ENUM (
    'mean_difference', 'standardised_mean_difference', 'ratio_of_means',
    'percent_change', 'hedges_g'
);

CREATE TYPE ref.exposure_class AS ENUM (
    'prescribed_dose',       -- what the protocol said to take
    'dietary_intake',        -- measured by FFQ / 24 h recall
    'erythrocyte_biomarker',
    'plasma_biomarker',
    'skin_biomarker'
);

CREATE TYPE ref.rob_framework AS ENUM ('rob2', 'robins_i');
CREATE TYPE ref.rob_judgement AS ENUM (
    'low', 'some_concerns', 'high',           -- RoB 2
    'moderate', 'serious', 'critical', 'no_information'  -- ROBINS-I
);

CREATE TYPE ref.screening_stage AS ENUM ('title_abstract', 'full_text');
CREATE TYPE ref.screening_decision AS ENUM ('include', 'exclude', 'unclear_pending');

CREATE TYPE ref.extraction_status AS ENUM (
    'not_started', 'abstract_only', 'full_text_requested', 'full_text_obtained',
    'extracted', 'verified', 'blocked_no_access'
);

-- =====================================================================================
-- ref: reference data
-- =====================================================================================

CREATE TABLE ref.nutrients (
    nutrient_code    text PRIMARY KEY,          -- 'EPA', 'LA', 'BETA_CAROTENE'
    display_name     text NOT NULL,
    nutrient_class   text NOT NULL,             -- 'omega3_pufa', 'carotenoid', ...
    canonical_unit   text NOT NULL,             -- unit all standardised values use
    fdc_nutrient_id  integer,                   -- USDA FoodData Central nutrient id
    nhanes_variable  text,                      -- e.g. 'DR1TP205'
    synonyms         text[] DEFAULT '{}',
    notes            text
);
COMMENT ON TABLE ref.nutrients IS
  'Master nutrient vocabulary. Joins the literature dataset to FoodData Central and NHANES.';

CREATE TABLE ref.unit_conversions (
    from_unit        text NOT NULL,
    to_unit          text NOT NULL,
    factor           numeric NOT NULL,          -- to_value = from_value * factor
    quantity_domain  text NOT NULL,             -- 'mass', 'uv_dose', 'duration', 'irradiance'
    method_note      text,
    PRIMARY KEY (from_unit, to_unit)
);
COMMENT ON TABLE ref.unit_conversions IS
  'Explicit conversion registry. Conversions are never applied by inline literals; a value
   without a matching row here cannot be standardised and stays NULL with a provenance note.';

CREATE TABLE ref.exclusion_reasons (
    reason_code  text PRIMARY KEY,
    label        text NOT NULL,
    stage        ref.screening_stage NOT NULL,
    description  text
);

-- =====================================================================================
-- lit: search, screening and PRISMA accounting
-- =====================================================================================

CREATE TABLE lit.search_queries (
    query_id      text PRIMARY KEY,             -- 'q01_med_omega3'
    source        text NOT NULL,                -- 'pubmed', 'geo', 'embase'
    query_string  text NOT NULL,
    executed_at   timestamptz NOT NULL,
    total_hits    integer NOT NULL,
    retrieved     integer NOT NULL,
    truncated     boolean GENERATED ALWAYS AS (retrieved < total_hits) STORED,
    notes         text
);
COMMENT ON COLUMN lit.search_queries.truncated IS
  'True when a retmax cap hid results. Phase 1 had three such queries; PRISMA must disclose them.';

CREATE TABLE lit.records (
    record_id      bigserial PRIMARY KEY,
    pubmed_id      text UNIQUE,
    doi            text,
    pmcid          text,
    title          text NOT NULL,
    journal        text,
    pub_year       integer,
    publication_types text[] DEFAULT '{}',
    abstract       text,
    retrieval_date date NOT NULL,
    source_url     text,
    CONSTRAINT records_year_sane CHECK (pub_year IS NULL OR pub_year BETWEEN 1900 AND 2100)
);

CREATE TABLE lit.search_results (
    query_id   text NOT NULL REFERENCES lit.search_queries(query_id) ON DELETE CASCADE,
    record_id  bigint NOT NULL REFERENCES lit.records(record_id) ON DELETE CASCADE,
    PRIMARY KEY (query_id, record_id)
);

CREATE TABLE lit.screening_decisions (
    decision_id   bigserial PRIMARY KEY,
    record_id     bigint NOT NULL REFERENCES lit.records(record_id) ON DELETE CASCADE,
    stage         ref.screening_stage NOT NULL,
    decision      ref.screening_decision NOT NULL,
    reason_code   text REFERENCES ref.exclusion_reasons(reason_code),
    screener      text NOT NULL,                -- 'rule_based_v1' or a person
    decided_at    timestamptz NOT NULL DEFAULT now(),
    evidence_terms jsonb,                       -- what the rule matched, for auditability
    notes         text,
    UNIQUE (record_id, stage, screener),
    -- an exclusion must always say why
    CONSTRAINT screening_exclusion_needs_reason
        CHECK (decision <> 'exclude' OR reason_code IS NOT NULL)
);

-- =====================================================================================
-- lit: trials, publications, arms
-- =====================================================================================

CREATE TABLE lit.trial_families (
    trial_family_id  bigserial PRIMARY KEY,
    family_key       text UNIQUE NOT NULL,      -- 'rhodes_2003', 'pilkington_2013'
    family_label     text NOT NULL,
    design           ref.study_design NOT NULL,
    registry_id      text,                      -- NCT / ISRCTN
    registry_source  text,
    research_group   text,                      -- Phase 1: clustering by group matters
    institution      text,
    country          text,
    n_randomised     integer,                   -- the ONE true participant count
    recruitment_year_start integer,
    recruitment_year_end   integer,
    notes            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT tf_n_sane CHECK (n_randomised IS NULL OR n_randomised BETWEEN 1 AND 100000)
);
COMMENT ON TABLE lit.trial_families IS
  'One row per actual experiment. Participant counts and sensitivity analyses are keyed here,
   never on lit.studies, so that companion publications cannot inflate the evidence base.';

CREATE TABLE lit.studies (
    study_id         bigserial PRIMARY KEY,
    trial_family_id  bigint REFERENCES lit.trial_families(trial_family_id) ON DELETE SET NULL,
    record_id        bigint UNIQUE REFERENCES lit.records(record_id),
    report_role      ref.report_role NOT NULL DEFAULT 'primary_outcome_report',
    title            text NOT NULL,
    authors          text[],
    pub_year         integer,
    journal          text,
    doi              text,
    pubmed_id        text UNIQUE,
    pmcid            text,
    country          text,
    funding_source   text,
    funding_type     text,                      -- 'industry', 'public', 'mixed', 'none_declared'
    conflicts_of_interest text,
    open_access      boolean NOT NULL DEFAULT false,
    full_text_status ref.extraction_status NOT NULL DEFAULT 'not_started',
    source_url       text,
    retrieval_date   date,
    notes            text
);
COMMENT ON TABLE lit.studies IS 'One row per PUBLICATION. Several rows may point at one trial_family.';

-- At most one publication per trial may be flagged as the primary outcome report.
CREATE UNIQUE INDEX studies_one_primary_per_family
    ON lit.studies (trial_family_id)
    WHERE report_role = 'primary_outcome_report';

CREATE TABLE lit.study_arms (
    arm_id           bigserial PRIMARY KEY,
    trial_family_id  bigint NOT NULL REFERENCES lit.trial_families(trial_family_id) ON DELETE CASCADE,
    arm_key          text NOT NULL,             -- 'epa_4g', 'oleic_acid_control'
    arm_label        text NOT NULL,
    arm_role         ref.arm_role NOT NULL,
    n_allocated      integer,
    n_analysed       integer,
    n_completed      integer,
    n_male           integer,
    n_female         integer,
    mean_age         numeric,
    sd_age           numeric,
    age_min          numeric,
    age_max          numeric,
    fitzpatrick_reported text,                  -- verbatim, e.g. 'I-II'
    fitzpatrick_min  smallint,
    fitzpatrick_max  smallint,
    population_type  ref.population_type NOT NULL DEFAULT 'unclear',
    notes            text,
    UNIQUE (trial_family_id, arm_key),
    CONSTRAINT arm_n_sane        CHECK (n_allocated IS NULL OR n_allocated BETWEEN 1 AND 100000),
    CONSTRAINT arm_analysed_lte  CHECK (n_analysed IS NULL OR n_allocated IS NULL OR n_analysed <= n_allocated),
    CONSTRAINT arm_age_sane      CHECK (mean_age IS NULL OR mean_age BETWEEN 0 AND 120),
    CONSTRAINT arm_sex_sane      CHECK (n_male IS NULL OR n_female IS NULL OR n_allocated IS NULL
                                        OR n_male + n_female <= n_allocated),
    CONSTRAINT arm_fitz_sane     CHECK (fitzpatrick_min IS NULL OR fitzpatrick_min BETWEEN 1 AND 6),
    CONSTRAINT arm_fitz_order    CHECK (fitzpatrick_min IS NULL OR fitzpatrick_max IS NULL
                                        OR fitzpatrick_min <= fitzpatrick_max)
);
COMMENT ON TABLE lit.study_arms IS
  'Arms belong to the TRIAL, not to a publication. This is what prevents double counting.';

-- =====================================================================================
-- lit: interventions and nutrient exposure
-- =====================================================================================

CREATE TABLE lit.interventions (
    intervention_id  bigserial PRIMARY KEY,
    arm_id           bigint NOT NULL REFERENCES lit.study_arms(arm_id) ON DELETE CASCADE,
    intervention_type ref.intervention_type NOT NULL,
    product_name     text,
    manufacturer     text,
    delivery_format  text,                      -- 'capsule', 'oil', 'beverage', 'whole food'
    duration_value   numeric,
    duration_unit    text,
    duration_days    numeric,                   -- standardised
    duration_conversion_method text,
    compliance_method text,
    compliance_value numeric,
    notes            text,
    CONSTRAINT interv_duration_sane CHECK (duration_days IS NULL OR duration_days BETWEEN 0 AND 3650)
);

-- A supplement is a BAG of nutrients. This table is what makes the Bend Skincare
-- confound (5 simultaneous active ingredients) visible and analysable instead of hidden.
CREATE TABLE lit.intervention_components (
    component_id     bigserial PRIMARY KEY,
    intervention_id  bigint NOT NULL REFERENCES lit.interventions(intervention_id) ON DELETE CASCADE,
    nutrient_code    text NOT NULL REFERENCES ref.nutrients(nutrient_code),
    is_active_ingredient boolean NOT NULL DEFAULT true,
    daily_dose_original_value numeric,
    daily_dose_original_unit  text,
    daily_dose_std_value      numeric,          -- in ref.nutrients.canonical_unit
    daily_dose_std_unit       text,
    conversion_method         text,
    notes            text,
    UNIQUE (intervention_id, nutrient_code),
    CONSTRAINT comp_dose_nonneg CHECK (daily_dose_original_value IS NULL OR daily_dose_original_value >= 0),
    CONSTRAINT comp_std_nonneg  CHECK (daily_dose_std_value IS NULL OR daily_dose_std_value >= 0),
    -- a standardised value must declare how it was produced
    CONSTRAINT comp_std_needs_method
        CHECK (daily_dose_std_value IS NULL OR conversion_method IS NOT NULL)
);

CREATE TABLE lit.arm_nutrient_exposures (
    exposure_id      bigserial PRIMARY KEY,
    arm_id           bigint NOT NULL REFERENCES lit.study_arms(arm_id) ON DELETE CASCADE,
    nutrient_code    text NOT NULL REFERENCES ref.nutrients(nutrient_code),
    exposure_class   ref.exposure_class NOT NULL,
    timepoint_label  text NOT NULL DEFAULT 'baseline',
    timepoint_days   numeric,
    original_value   numeric,
    original_unit    text,
    std_value        numeric,
    std_unit         text,
    conversion_method text,
    measurement_method text,                    -- '24h recall', 'GC', 'LC-MS/MS'
    n_analysed       integer,
    dispersion_type  ref.dispersion_type NOT NULL DEFAULT 'none',
    dispersion_value numeric,
    notes            text,
    UNIQUE (arm_id, nutrient_code, exposure_class, timepoint_label),
    CONSTRAINT expo_nonneg CHECK (original_value IS NULL OR original_value >= 0),
    CONSTRAINT expo_disp_pairs CHECK (
        (dispersion_type = 'none' AND dispersion_value IS NULL)
        OR (dispersion_type <> 'none' AND dispersion_value IS NOT NULL))
);
COMMENT ON TABLE lit.arm_nutrient_exposures IS
  'Long-format nutrient exposure: measured intake and biomarkers. Replaces the wide
   fatty_acids/antioxidants tables; those names survive as views at the end of this file.';

-- =====================================================================================
-- lit: UV protocol and outcomes
-- =====================================================================================

CREATE TABLE lit.uv_protocols (
    protocol_id      bigserial PRIMARY KEY,
    trial_family_id  bigint NOT NULL REFERENCES lit.trial_families(trial_family_id) ON DELETE CASCADE,
    protocol_key     text NOT NULL,
    source_type      ref.uv_source_type NOT NULL,
    erythema_scoring ref.erythema_scoring NOT NULL,
    lamp_model       text,
    wavelength_min_nm numeric,
    wavelength_max_nm numeric,
    peak_wavelength_nm numeric,
    irradiance_value numeric,                   -- needed to convert exposure TIME to dose
    irradiance_unit  text,
    reading_time_hours numeric,
    body_site        text,
    notes            text,
    UNIQUE (trial_family_id, protocol_key),
    CONSTRAINT uv_wl_order CHECK (wavelength_min_nm IS NULL OR wavelength_max_nm IS NULL
                                  OR wavelength_min_nm <= wavelength_max_nm),
    CONSTRAINT uv_wl_sane  CHECK (wavelength_min_nm IS NULL OR wavelength_min_nm BETWEEN 100 AND 1000)
);
COMMENT ON TABLE lit.uv_protocols IS
  'source_type and erythema_scoring are NOT NULL by design: MED is not comparable across
   UV sources or scoring methods, so an outcome cannot be stored without declaring both.';

CREATE TABLE lit.outcomes (
    outcome_id       bigserial PRIMARY KEY,
    arm_id           bigint NOT NULL REFERENCES lit.study_arms(arm_id) ON DELETE CASCADE,
    reported_in_study_id bigint NOT NULL REFERENCES lit.studies(study_id),
    protocol_id      bigint REFERENCES lit.uv_protocols(protocol_id),
    outcome_domain   ref.outcome_domain NOT NULL,
    outcome_name     text NOT NULL,             -- 'MED', 'p53+ cells per 100 epidermal cells'
    timepoint_label  text NOT NULL,             -- 'baseline', '3 months', 'post-washout'
    timepoint_days   numeric,
    value_type       ref.value_type NOT NULL,
    original_value   numeric,
    original_unit    text,
    std_value        numeric,
    std_unit         text,
    conversion_method text,
    dispersion_type  ref.dispersion_type NOT NULL DEFAULT 'none',
    dispersion_value numeric,
    ci_low           numeric,
    ci_high          numeric,
    n_analysed       integer,
    p_value          numeric,
    p_value_operator text DEFAULT '=',          -- '=', '<', '>'
    comparison       text,                      -- 'vs baseline', 'vs control arm'
    use_in_synthesis boolean NOT NULL DEFAULT false,
    synthesis_exclusion_reason text,
    notes            text,
    CONSTRAINT outcome_p_sane CHECK (p_value IS NULL OR (p_value >= 0 AND p_value <= 1)),
    CONSTRAINT outcome_p_op   CHECK (p_value_operator IN ('=', '<', '>', '<=', '>=')),
    CONSTRAINT outcome_ci_order CHECK (ci_low IS NULL OR ci_high IS NULL OR ci_low <= ci_high),
    -- dispersion_type dictates which dispersion columns must be populated
    CONSTRAINT outcome_disp_pairs CHECK (
        CASE dispersion_type
            WHEN 'none'  THEN dispersion_value IS NULL AND ci_low IS NULL AND ci_high IS NULL
            WHEN 'ci95'  THEN ci_low IS NOT NULL AND ci_high IS NOT NULL
            WHEN 'range' THEN ci_low IS NOT NULL AND ci_high IS NOT NULL
            WHEN 'iqr'   THEN ci_low IS NOT NULL AND ci_high IS NOT NULL
            ELSE dispersion_value IS NOT NULL          -- sd, se
        END),
    CONSTRAINT outcome_std_needs_method
        CHECK (std_value IS NULL OR conversion_method IS NOT NULL),
    -- an erythema threshold cannot be stored without a UV protocol to interpret it
    CONSTRAINT outcome_erythema_needs_protocol
        CHECK (outcome_domain <> 'erythema_threshold' OR protocol_id IS NOT NULL),
    -- a primary-outcome row left out of the synthesis must say why
    CONSTRAINT outcome_synth_exclusion CHECK (
        use_in_synthesis
        OR outcome_domain <> 'erythema_threshold'
        OR synthesis_exclusion_reason IS NOT NULL)
);

-- THE anti-double-counting guard. Two companion publications reporting the same MED for
-- the same arm and timepoint cannot both be flagged into the synthesis set.
CREATE UNIQUE INDEX outcomes_one_synthesis_row_per_arm_measure
    ON lit.outcomes (arm_id, outcome_domain, outcome_name, timepoint_label)
    WHERE use_in_synthesis;

CREATE INDEX outcomes_domain_idx ON lit.outcomes (outcome_domain);
CREATE INDEX outcomes_arm_idx    ON lit.outcomes (arm_id);

-- =====================================================================================
-- lit: DERIVED quantities -- kept strictly apart from reported values
-- =====================================================================================

CREATE TABLE lit.effect_sizes (
    effect_id        bigserial PRIMARY KEY,
    trial_family_id  bigint NOT NULL REFERENCES lit.trial_families(trial_family_id) ON DELETE CASCADE,
    comparison_arm_id bigint NOT NULL REFERENCES lit.study_arms(arm_id),
    reference_arm_id bigint REFERENCES lit.study_arms(arm_id),  -- NULL for within-arm pre/post
    outcome_domain   ref.outcome_domain NOT NULL,
    outcome_name     text NOT NULL,
    measure          ref.effect_measure NOT NULL,
    value            numeric NOT NULL,
    standard_error   numeric,
    variance         numeric,
    ci_low           numeric,
    ci_high          numeric,
    n_comparison     integer,
    n_reference      integer,
    computation_method text NOT NULL,           -- named function, e.g. 'smd_hedges_g_v1'
    input_outcome_ids bigint[] NOT NULL,
    assumptions      jsonb,                     -- e.g. {"imputed_corr": 0.5}
    computed_at      timestamptz NOT NULL DEFAULT now(),
    pipeline_version text NOT NULL,
    CONSTRAINT es_ci_order CHECK (ci_low IS NULL OR ci_high IS NULL OR ci_low <= ci_high),
    CONSTRAINT es_se_nonneg CHECK (standard_error IS NULL OR standard_error >= 0)
);
COMMENT ON TABLE lit.effect_sizes IS
  'Computed, never transcribed. Every row records the function, inputs, assumptions and
   pipeline version that produced it, so the whole table is reproducible from lit.outcomes.';

-- =====================================================================================
-- lit: risk of bias (RoB 2 for randomised, ROBINS-I for the rest)
-- =====================================================================================

CREATE TABLE lit.rob_assessments (
    rob_id           bigserial PRIMARY KEY,
    trial_family_id  bigint NOT NULL REFERENCES lit.trial_families(trial_family_id) ON DELETE CASCADE,
    framework        ref.rob_framework NOT NULL,
    outcome_domain   ref.outcome_domain NOT NULL,  -- RoB 2 is assessed per outcome
    overall_judgement ref.rob_judgement NOT NULL,
    assessor         text NOT NULL,
    assessed_at      date NOT NULL,
    rationale        text,
    UNIQUE (trial_family_id, framework, outcome_domain, assessor)
);

CREATE TABLE lit.rob_domain_judgements (
    rob_id       bigint NOT NULL REFERENCES lit.rob_assessments(rob_id) ON DELETE CASCADE,
    domain_code  text NOT NULL,                 -- 'D1_randomisation', 'D3_missing_data', ...
    judgement    ref.rob_judgement NOT NULL,
    rationale    text,
    PRIMARY KEY (rob_id, domain_code)
);

-- =====================================================================================
-- PROVENANCE -- one row per extracted FIELD, not per record
-- =====================================================================================

CREATE TABLE lit.value_provenance (
    provenance_id    bigserial PRIMARY KEY,
    entity_table     text NOT NULL,             -- 'lit.outcomes'
    entity_id        bigint NOT NULL,
    field_name       text NOT NULL,             -- 'original_value'
    value_class      ref.value_class NOT NULL,
    source_study_id  bigint REFERENCES lit.studies(study_id),
    source_locator   text,                      -- 'Table 2, row 3' / 'Figure 2B' / 'Abstract'
    extraction_method ref.extraction_method NOT NULL,
    extractor        text NOT NULL,
    extraction_date  date NOT NULL,
    confidence       ref.confidence NOT NULL,
    derivation_note  text,                      -- the arithmetic, if derived
    notes            text,
    UNIQUE (entity_table, entity_id, field_name),
    -- anything not straight off the page must explain itself
    CONSTRAINT prov_derived_needs_note
        CHECK (value_class IN ('reported', 'not_reported') OR derivation_note IS NOT NULL),
    -- a value read off a plot is never high confidence
    CONSTRAINT prov_digitised_not_high
        CHECK (value_class <> 'digitised_from_figure' OR confidence <> 'high')
);
COMMENT ON TABLE lit.value_provenance IS
  'Field-level provenance. Answers "where exactly did this number come from" for every
   value in the database, including whether it was read off a figure rather than a table.';

-- =====================================================================================
-- mol: molecular datasets
-- =====================================================================================

CREATE TABLE mol.datasets (
    dataset_id       bigserial PRIMARY KEY,
    accession        text UNIQUE NOT NULL,      -- 'GSE86406'
    source           text NOT NULL DEFAULT 'GEO',
    title            text NOT NULL,
    summary          text,
    organism         text,
    tissue           text,
    cell_type        text,
    in_vivo          boolean,
    uv_source_type   ref.uv_source_type,
    wavelength_min_nm numeric,
    wavelength_max_nm numeric,
    uv_dose_value    numeric,
    uv_dose_unit     text,
    dose_expressed_in_med boolean DEFAULT false,
    timepoints_hours numeric[],
    platform         text,
    n_samples        integer,
    has_nutritional_intervention boolean NOT NULL DEFAULT false,
    nutrient_code    text REFERENCES ref.nutrients(nutrient_code),
    linked_pubmed_ids text[],
    url              text,
    retrieval_date   date,
    notes            text
);
COMMENT ON COLUMN mol.datasets.has_nutritional_intervention IS
  'Phase 1 found exactly one such human in-vivo dataset: GSE86406 (oral vitamin D, sunburn).';

CREATE TABLE mol.samples (
    sample_id     bigserial PRIMARY KEY,
    dataset_id    bigint NOT NULL REFERENCES mol.datasets(dataset_id) ON DELETE CASCADE,
    geo_sample_id text NOT NULL,                -- GSM id
    condition     text,
    treatment_group text,
    uv_exposed    boolean,
    timepoint_hours numeric,
    donor_id      text,
    UNIQUE (dataset_id, geo_sample_id)
);

CREATE TABLE mol.differential_expression (
    dataset_id      bigint NOT NULL REFERENCES mol.datasets(dataset_id) ON DELETE CASCADE,
    contrast        text NOT NULL,              -- 'UVR_24h_vs_unexposed'
    gene_symbol     text NOT NULL,
    ensembl_id      text,
    log_fold_change numeric,
    p_value         numeric,
    adjusted_p_value numeric,
    base_mean       numeric,
    pipeline_version text NOT NULL,
    PRIMARY KEY (dataset_id, contrast, gene_symbol),
    CONSTRAINT de_p_sane CHECK (p_value IS NULL OR (p_value >= 0 AND p_value <= 1))
);

-- =====================================================================================
-- BACKWARD-COMPATIBLE VIEWS (wide shape from the original outline)
-- =====================================================================================

CREATE VIEW lit.fatty_acids AS
SELECT arm_id,
       max(std_value) FILTER (WHERE nutrient_code = 'EPA')  AS epa,
       max(std_value) FILTER (WHERE nutrient_code = 'DHA')  AS dha,
       max(std_value) FILTER (WHERE nutrient_code = 'ALA')  AS ala,
       max(std_value) FILTER (WHERE nutrient_code = 'LA')   AS linoleic_acid,
       max(std_value) FILTER (WHERE nutrient_code = 'AA')   AS arachidonic_acid,
       max(std_value) FILTER (WHERE nutrient_code = 'OA')   AS oleic_acid,
       max(std_value) FILTER (WHERE nutrient_code = 'SFA')  AS saturated_fat,
       max(std_value) FILTER (WHERE nutrient_code = 'MUFA') AS mufa,
       max(std_value) FILTER (WHERE nutrient_code = 'PUFA') AS pufa,
       coalesce(max(std_value) FILTER (WHERE nutrient_code = 'LA'), 0)
         + coalesce(max(std_value) FILTER (WHERE nutrient_code = 'AA'), 0)  AS omega6_total,
       coalesce(max(std_value) FILTER (WHERE nutrient_code = 'EPA'), 0)
         + coalesce(max(std_value) FILTER (WHERE nutrient_code = 'DHA'), 0)
         + coalesce(max(std_value) FILTER (WHERE nutrient_code = 'ALA'), 0) AS omega3_total
FROM lit.arm_nutrient_exposures
GROUP BY arm_id;

CREATE VIEW lit.antioxidants AS
SELECT arm_id,
       max(std_value) FILTER (WHERE nutrient_code = 'VIT_C')         AS vitamin_c,
       max(std_value) FILTER (WHERE nutrient_code = 'VIT_E')         AS vitamin_e,
       max(std_value) FILTER (WHERE nutrient_code = 'BETA_CAROTENE') AS beta_carotene,
       max(std_value) FILTER (WHERE nutrient_code = 'LYCOPENE')      AS lycopene,
       max(std_value) FILTER (WHERE nutrient_code = 'LUTEIN')        AS lutein,
       max(std_value) FILTER (WHERE nutrient_code = 'SELENIUM')      AS selenium,
       max(std_value) FILTER (WHERE nutrient_code = 'POLYPHENOL')    AS polyphenols
FROM lit.arm_nutrient_exposures
GROUP BY arm_id;

-- Convenience view: how confounded is each arm's intervention?
CREATE VIEW lit.intervention_confounding AS
SELECT i.arm_id,
       i.intervention_id,
       count(*) FILTER (WHERE c.is_active_ingredient) AS n_active_components,
       array_agg(c.nutrient_code ORDER BY c.nutrient_code) AS components,
       count(*) FILTER (WHERE c.is_active_ingredient) > 1 AS is_multi_component
FROM lit.interventions i
JOIN lit.intervention_components c USING (intervention_id)
GROUP BY i.arm_id, i.intervention_id;

-- Convenience view: the de-duplicated synthesis set.
CREATE VIEW lit.synthesis_set AS
SELECT tf.family_key, tf.design, tf.research_group,
       a.arm_key, a.arm_role, a.population_type, a.n_analysed,
       o.outcome_domain, o.outcome_name, o.timepoint_label,
       o.std_value, o.std_unit, o.dispersion_type, o.dispersion_value,
       p.source_type AS uv_source, p.erythema_scoring,
       s.pubmed_id AS reported_in_pmid
FROM lit.outcomes o
JOIN lit.study_arms a       ON a.arm_id = o.arm_id
JOIN lit.trial_families tf  ON tf.trial_family_id = a.trial_family_id
JOIN lit.studies s          ON s.study_id = o.reported_in_study_id
LEFT JOIN lit.uv_protocols p ON p.protocol_id = o.protocol_id
WHERE o.use_in_synthesis;
