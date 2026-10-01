"""Schema-level guarantees for the NPI evidence database.

These are not style checks. Each test asserts that the database physically refuses to
store a class of error that would corrupt the meta-analysis.

Every test builds its own trial via the `trial` fixture and runs inside a transaction that
is rolled back, so results do not depend on which evidence is currently loaded.
"""
import psycopg2
import pytest

# ---------------------------------------------------------------- trial_families

def test_companion_publications_do_not_inflate_participant_count(cur, trial):
    """Two publications, one 42-person trial. Counting per publication would say 84."""
    tf = trial["trial_family_id"]
    cur.execute("SELECT n_randomised FROM lit.trial_families WHERE trial_family_id=%s", (tf,))
    per_trial = cur.fetchone()[0]
    cur.execute("""SELECT sum(tf.n_randomised) FROM lit.studies s
                   JOIN lit.trial_families tf USING (trial_family_id)
                   WHERE tf.trial_family_id=%s""", (tf,))
    per_publication = cur.fetchone()[0]
    assert per_trial == 42
    assert per_publication == 84, "fixture should demonstrate the inflation being prevented"


def test_arms_belong_to_trial_not_publication(cur, trial):
    tf = trial["trial_family_id"]
    cur.execute("SELECT count(*) FROM lit.study_arms WHERE trial_family_id=%s", (tf,))
    assert cur.fetchone()[0] == 2
    cur.execute("SELECT count(*) FROM lit.studies WHERE trial_family_id=%s", (tf,))
    assert cur.fetchone()[0] == 2


def test_only_one_primary_report_per_trial_family(cur, trial):
    with pytest.raises(psycopg2.errors.UniqueViolation):
        cur.execute("""INSERT INTO lit.studies (trial_family_id, report_role, title)
                       VALUES (%s,'primary_outcome_report','A second primary report')""",
                    (trial["trial_family_id"],))


# ---------------------------------------------------------------- double counting

def test_duplicate_synthesis_row_rejected(cur, trial):
    """A companion paper repeating the same MED cannot also enter the synthesis set."""
    with pytest.raises(psycopg2.errors.UniqueViolation):
        cur.execute("""
            INSERT INTO lit.outcomes (arm_id, reported_in_study_id, protocol_id, outcome_domain,
                outcome_name, timepoint_label, value_type, original_value, original_unit,
                dispersion_type, dispersion_value, use_in_synthesis)
            VALUES (%s,%s,%s,'erythema_threshold','MED','3 months','mean',49,'mJ/cm2','sd',16,true)
        """, (trial["arms"]["t_active"], trial["studies"]["T15362934"],
              trial["protocols"]["t_ssr"]))


def test_companion_may_store_same_value_when_not_flagged_for_synthesis(cur, trial):
    """De-duplication restricts the synthesis set; it does not destroy evidence."""
    cur.execute("""
        INSERT INTO lit.outcomes (arm_id, reported_in_study_id, protocol_id, outcome_domain,
            outcome_name, timepoint_label, value_type, original_value, original_unit,
            dispersion_type, dispersion_value, use_in_synthesis, synthesis_exclusion_reason)
        VALUES (%s,%s,%s,'erythema_threshold','MED','3 months','mean',49,'mJ/cm2','sd',16,false,
                'companion publication')
        RETURNING outcome_id
    """, (trial["arms"]["t_active"], trial["studies"]["T15362934"], trial["protocols"]["t_ssr"]))
    assert cur.fetchone()[0] is not None


# ---------------------------------------------------------------- outcome integrity

def test_erythema_outcome_requires_uv_protocol(cur, trial):
    """MED without a declared UV source and scoring method is uninterpretable."""
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""
            INSERT INTO lit.outcomes (arm_id, reported_in_study_id, outcome_domain, outcome_name,
                timepoint_label, value_type, original_value, original_unit, dispersion_type,
                use_in_synthesis, synthesis_exclusion_reason)
            VALUES (%s,%s,'erythema_threshold','MED','6 months','mean',50,'mJ/cm2','none',false,'x')
        """, (trial["arms"]["t_active"], trial["studies"]["T12771037"]))


def test_uv_protocol_cannot_omit_scoring_method(cur, trial):
    with pytest.raises(psycopg2.errors.NotNullViolation):
        cur.execute("""INSERT INTO lit.uv_protocols (trial_family_id, protocol_key, source_type)
                       VALUES (%s,'no_scoring','broadband_uvb')""", (trial["trial_family_id"],))


def test_standardised_value_requires_conversion_method(cur, trial):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""
            INSERT INTO lit.outcomes (arm_id, reported_in_study_id, protocol_id, outcome_domain,
                outcome_name, timepoint_label, value_type, original_value, original_unit,
                std_value, std_unit, dispersion_type, use_in_synthesis, synthesis_exclusion_reason)
            VALUES (%s,%s,%s,'erythema_threshold','MED','9 months','mean',50,'mJ/cm2',500,'J/m2',
                    'none',false,'x')
        """, (trial["arms"]["t_active"], trial["studies"]["T12771037"],
              trial["protocols"]["t_ssr"]))


def test_dispersion_type_and_value_must_agree(cur, trial):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""
            INSERT INTO lit.outcomes (arm_id, reported_in_study_id, protocol_id, outcome_domain,
                outcome_name, timepoint_label, value_type, original_value, original_unit,
                dispersion_type, dispersion_value, use_in_synthesis, synthesis_exclusion_reason)
            VALUES (%s,%s,%s,'erythema_threshold','MED','12 months','mean',50,'mJ/cm2',
                    'sd',NULL,false,'x')
        """, (trial["arms"]["t_active"], trial["studies"]["T12771037"],
              trial["protocols"]["t_ssr"]))


def test_impossible_p_value_rejected(cur, trial):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""
            INSERT INTO lit.outcomes (arm_id, reported_in_study_id, protocol_id, outcome_domain,
                outcome_name, timepoint_label, value_type, original_value, original_unit,
                dispersion_type, p_value, use_in_synthesis, synthesis_exclusion_reason)
            VALUES (%s,%s,%s,'erythema_threshold','MED','x','mean',50,'mJ/cm2','none',1.4,false,'x')
        """, (trial["arms"]["t_active"], trial["studies"]["T12771037"],
              trial["protocols"]["t_ssr"]))


# ---------------------------------------------------------------- provenance

def test_digitised_value_cannot_claim_high_confidence(cur):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""
            INSERT INTO lit.value_provenance (entity_table, entity_id, field_name, value_class,
                source_locator, extraction_method, extractor, extraction_date, confidence,
                derivation_note)
            VALUES ('lit.outcomes',999999,'original_value','digitised_from_figure','Figure 2B',
                    'figure_digitiser','tester','2026-08-19','high','read from plot')
        """)


def test_derived_value_requires_derivation_note(cur):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""
            INSERT INTO lit.value_provenance (entity_table, entity_id, field_name, value_class,
                source_locator, extraction_method, extractor, extraction_date, confidence)
            VALUES ('lit.outcomes',999998,'std_value','derived','Table 1',
                    'manual','tester','2026-08-19','medium')
        """)


def test_provenance_is_unique_per_field(cur):
    cur.execute("""
        INSERT INTO lit.value_provenance (entity_table, entity_id, field_name, value_class,
            source_locator, extraction_method, extractor, extraction_date, confidence)
        VALUES ('lit.outcomes',999997,'original_value','reported','Abstract',
                'manual','t1','2026-08-19','high')
    """)
    with pytest.raises(psycopg2.errors.UniqueViolation):
        cur.execute("""
            INSERT INTO lit.value_provenance (entity_table, entity_id, field_name, value_class,
                source_locator, extraction_method, extractor, extraction_date, confidence)
            VALUES ('lit.outcomes',999997,'original_value','reported','Abstract',
                    'manual','t2','2026-08-19','low')
        """)


# ---------------------------------------------------------------- screening / PRISMA

def test_exclusion_decision_requires_a_reason(cur):
    cur.execute("""INSERT INTO lit.records (title, retrieval_date)
                   VALUES ('test record','2026-08-19') RETURNING record_id""")
    rid = cur.fetchone()[0]
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""INSERT INTO lit.screening_decisions (record_id, stage, decision, screener)
                       VALUES (%s,'title_abstract','exclude','tester')""", (rid,))


def test_truncated_query_is_detected_automatically(cur):
    cur.execute("""INSERT INTO lit.search_queries
                   (query_id, source, query_string, executed_at, total_hits, retrieved)
                   VALUES ('t_trunc','pubmed','x',now(),917,200) RETURNING truncated""")
    assert cur.fetchone()[0] is True
    cur.execute("""INSERT INTO lit.search_queries
                   (query_id, source, query_string, executed_at, total_hits, retrieved)
                   VALUES ('t_full','pubmed','x',now(),7,7) RETURNING truncated""")
    assert cur.fetchone()[0] is False


def test_every_stored_number_carries_provenance(cur):
    """No numeric outcome may exist without a value_provenance row.

    schema.sql states this as an invariant -- "every single field carries a row in
    value_provenance classifying it" -- but no DDL enforces it and none can: the link is
    polymorphic (entity_table text, entity_id bigint) with no foreign key, so PostgreSQL
    cannot check it. The Pydantic contract in src/extraction/schemas.py makes Quantity
    impossible to build without Provenance, which is the real guard; this test is what
    catches anything that writes to the database around it, including psql by hand.
    """
    cur.execute("""
        SELECT count(*) FROM lit.outcomes o
         WHERE (o.original_value IS NOT NULL OR o.std_value IS NOT NULL)
           AND NOT EXISTS (SELECT 1 FROM lit.value_provenance vp
                            WHERE vp.entity_table = 'lit.outcomes'
                              AND vp.entity_id = o.outcome_id)
    """)
    assert cur.fetchone()[0] == 0


def test_no_provenance_row_points_at_a_vanished_outcome(cur):
    """The same missing foreign key lets provenance outlive what it describes."""
    cur.execute("""
        SELECT count(*) FROM lit.value_provenance vp
         WHERE vp.entity_table = 'lit.outcomes'
           AND NOT EXISTS (SELECT 1 FROM lit.outcomes o WHERE o.outcome_id = vp.entity_id)
    """)
    assert cur.fetchone()[0] == 0


def test_effect_sizes_reference_outcomes_that_exist(cur):
    """input_outcome_ids is a bigint[], so it has no referential integrity either."""
    cur.execute("""
        SELECT count(*) FROM lit.effect_sizes es
         WHERE EXISTS (SELECT 1 FROM unnest(es.input_outcome_ids) i
                        WHERE NOT EXISTS (SELECT 1 FROM lit.outcomes o
                                           WHERE o.outcome_id = i))
    """)
    assert cur.fetchone()[0] == 0


def test_positive_screening_decisions_cite_their_evidence(cur):
    """A decision made because something matched must record what matched.

    evidence_terms records the strings that triggered a decision, so an inclusion or an
    exclusion for a positive finding -- it is a review, it is an animal study, the route is
    topical -- has something to cite. Exclusions for an absence (no human participants, no
    nutritional exposure) legitimately cite nothing, and some of those records carry no
    abstract at all, so they are exempt.

    This once failed silently for a third of the corpus: evidence_terms was read from
    data/interim_screening.json, written before the gap-search records were merged in, so
    695 of 2,128 decisions landed with '{}'.
    """
    cur.execute("""
        SELECT count(*) FROM lit.screening_decisions
         WHERE stage = 'title_abstract'
           AND evidence_terms = '{}'::jsonb
           AND (decision = 'include'
                OR reason_code IN ('review_article', 'animal_study', 'topical_route'))
    """)
    assert cur.fetchone()[0] == 0


def test_prisma_balances(cur):
    """Includes plus exclusions must account for every screened record."""
    cur.execute("""SELECT count(*) FILTER (WHERE decision='include'),
                          count(*) FILTER (WHERE decision='exclude'), count(*)
                   FROM lit.screening_decisions WHERE stage='title_abstract'""")
    inc, exc, total = cur.fetchone()
    if total == 0:
        pytest.skip("discovery corpus not loaded")
    assert inc + exc == total


# ---------------------------------------------------------------- arms / plausibility

def test_analysed_cannot_exceed_allocated(cur, trial):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""INSERT INTO lit.study_arms
            (trial_family_id, arm_key, arm_label, arm_role, n_allocated, n_analysed)
            VALUES (%s,'bad','bad','active_intervention',10,20)""", (trial["trial_family_id"],))


def test_impossible_fitzpatrick_rejected(cur, trial):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""INSERT INTO lit.study_arms
            (trial_family_id, arm_key, arm_label, arm_role, fitzpatrick_min)
            VALUES (%s,'bad2','bad','active_intervention',9)""", (trial["trial_family_id"],))


def test_negative_nutrient_dose_rejected(cur, trial):
    with pytest.raises(psycopg2.errors.CheckViolation):
        cur.execute("""INSERT INTO lit.intervention_components
            (intervention_id, nutrient_code, daily_dose_original_value, daily_dose_original_unit)
            VALUES (%s,'DHA',-1,'g/day')""", (trial["intervention_id"],))


# ---------------------------------------------------------------- units

def test_uv_dose_conversion_is_registered_and_correct(cur, trial):
    cur.execute("SELECT factor FROM ref.unit_conversions WHERE from_unit='mJ/cm2' AND to_unit='J/m2'")
    assert float(cur.fetchone()[0]) == 10.0
    cur.execute("""SELECT o.original_value, o.std_value, o.original_value * uc.factor
                   FROM lit.outcomes o
                   JOIN ref.unit_conversions uc
                     ON uc.from_unit = o.original_unit AND uc.to_unit = o.std_unit
                   WHERE o.arm_id=%s AND o.outcome_name='MED' AND o.timepoint_label='3 months'""",
                (trial["arms"]["t_active"],))
    _, stored, recomputed = cur.fetchone()
    assert float(stored) == float(recomputed) == 490.0


def test_med_is_deliberately_not_convertible(cur):
    """MED is lamp- and person-specific. No conversion row may claim otherwise."""
    cur.execute("SELECT count(*) FROM ref.unit_conversions WHERE from_unit ILIKE '%%MED%%'")
    assert cur.fetchone()[0] == 0


def test_vitamin_e_iu_conversion_is_form_specific(cur):
    """A single IU->mg factor for vitamin E would be wrong; natural and synthetic differ."""
    cur.execute("""SELECT from_unit, factor FROM ref.unit_conversions
                   WHERE to_unit='mg' AND from_unit LIKE 'IU_%%tocopherol' ORDER BY from_unit""")
    rows = {r[0]: float(r[1]) for r in cur.fetchall()}
    assert rows == {"IU_d_alpha_tocopherol": 0.67, "IU_dl_alpha_tocopherol": 0.45}


def test_mass_conversions_are_bidirectional(cur):
    """Carotenoid doses arrive in g/day but canonicalise to ug/day; both directions must exist."""
    cur.execute("""SELECT from_unit, to_unit, factor FROM ref.unit_conversions
                   WHERE quantity_domain='mass'
                     AND (from_unit, to_unit) IN (('g/day','ug/day'),('ug/day','g/day'))""")
    rows = {(f, t): float(k) for f, t, k in cur.fetchall()}
    assert rows[("g/day", "ug/day")] == 1_000_000
    assert rows[("ug/day", "g/day")] == 0.000001


def test_every_standardised_dose_declares_a_method(cur):
    """No standardised value anywhere in the loaded data may lack a conversion method."""
    cur.execute("""SELECT count(*) FROM lit.intervention_components
                   WHERE daily_dose_std_value IS NOT NULL AND conversion_method IS NULL""")
    assert cur.fetchone()[0] == 0


# ---------------------------------------------------------------- confounding view

def test_multi_component_intervention_is_flagged(cur, trial):
    """The Bend Skincare pattern: five active ingredients must be visible as confounded."""
    cur.execute("""INSERT INTO lit.interventions (arm_id, intervention_type, product_name)
                   VALUES (%s,'multi_component_supplement','Bend-style formula')
                   RETURNING intervention_id""", (trial["arms"]["t_comparator"],))
    iid = cur.fetchone()[0]
    for code, dose in [("EPA", 1.0), ("DHA", 0.4), ("GLA", 0.12), ("LUTEIN", 0.005),
                       ("VIT_D", 0.000025)]:
        cur.execute("""INSERT INTO lit.intervention_components
            (intervention_id, nutrient_code, daily_dose_original_value, daily_dose_original_unit)
            VALUES (%s,%s,%s,'g/day')""", (iid, code, dose))
    cur.execute("""SELECT n_active_components, is_multi_component
                   FROM lit.intervention_confounding WHERE intervention_id=%s""", (iid,))
    n, multi = cur.fetchone()
    assert n == 5 and multi is True


def test_single_component_intervention_not_flagged(cur, trial):
    cur.execute("""SELECT n_active_components, is_multi_component
                   FROM lit.intervention_confounding WHERE intervention_id=%s""",
                (trial["intervention_id"],))
    n, multi = cur.fetchone()
    assert n == 1 and multi is False
