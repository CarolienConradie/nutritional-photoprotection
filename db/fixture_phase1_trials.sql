-- =====================================================================================
-- Fixture: the two real omega-3 trial families that motivated the trial_families design.
-- Values are abstract-derived from Phase 1 and are NOT verified against full text.
-- This fixture exists to exercise the schema, not to seed the analysis dataset.
-- =====================================================================================

INSERT INTO lit.trial_families
  (family_key, family_label, design, research_group, institution, country, n_randomised) VALUES
 ('rhodes_2003','EPA 4 g/day vs oleic acid, 3 months','rct_parallel',
  'Rhodes / Photobiology Unit','University of Manchester','United Kingdom',42),
 ('pilkington_2013','EPA-rich n-3 PUFA 5 g/day vs control lipid, 12 weeks','rct_parallel',
  'Rhodes / Photobiology Unit','University of Manchester','United Kingdom',79);

-- Five PUBLICATIONS across those two trials.
INSERT INTO lit.studies
  (trial_family_id, report_role, title, pub_year, journal, doi, pubmed_id, pmcid, open_access) VALUES
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='rhodes_2003'),
  'primary_outcome_report','Effect of eicosapentaenoic acid on UVR-related cancer risk in humans',
  2003,'Carcinogenesis','10.1093/carcin/bgg038','12771037',NULL,false),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='rhodes_2003'),
  'companion_report','Influence of EPA on UVB generation of PGE2 and proinflammatory cytokines',
  2004,'Photochem Photobiol','10.1562/2004-01-27-RA-066','15362934',NULL,false),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='pilkington_2013'),
  'primary_outcome_report','RCT of oral omega-3 PUFA in SSR-induced suppression of cutaneous immune responses',
  2013,'Am J Clin Nutr','10.3945/ajcn.112.049494','23364005',NULL,false),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='pilkington_2013'),
  'companion_report','Impact of EPA ingestion on COX- and LOX-mediated eicosanoid synthesis in skin',
  2014,'Mol Nutr Food Res','10.1002/mnfr.201300405','24311515','PMC4377077',true),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='pilkington_2013'),
  'companion_report','Effect of oral EPA on epidermal Langerhans cell numbers and PGD2 production',
  2016,'Exp Dermatol','10.1111/exd.13177','27572109',NULL,false);

INSERT INTO lit.study_arms
  (trial_family_id, arm_key, arm_label, arm_role, n_allocated, n_analysed, population_type) VALUES
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='rhodes_2003'),
  'epa_4g','EPA 4 g/day','active_intervention',21,21,'healthy_volunteer'),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='rhodes_2003'),
  'oleic_4g','Oleic acid 4 g/day','active_comparator',21,21,'healthy_volunteer'),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='pilkington_2013'),
  'n3_5g','n-3 PUFA lipid 5 g/day (70% EPA, 10% DHA)','active_intervention',40,40,'healthy_volunteer'),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='pilkington_2013'),
  'control_lipid','Control lipid 5 g/day','placebo_control',39,33,'healthy_volunteer');

INSERT INTO lit.uv_protocols
  (trial_family_id, protocol_key, source_type, erythema_scoring, reading_time_hours) VALUES
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='rhodes_2003'),
  'ssr_med','solar_simulated','visual_med_24h',24),
 ((SELECT trial_family_id FROM lit.trial_families WHERE family_key='pilkington_2013'),
  'ssr_chs','solar_simulated','visual_med_24h',24);

INSERT INTO lit.interventions
  (arm_id, intervention_type, product_name, duration_value, duration_unit, duration_days,
   duration_conversion_method) VALUES
 ((SELECT arm_id FROM lit.study_arms WHERE arm_key='epa_4g'),
  'isolated_supplement','Purified EPA',3,'months',91.3125,'ref.unit_conversions months->days'),
 ((SELECT arm_id FROM lit.study_arms WHERE arm_key='oleic_4g'),
  'isolated_supplement','Purified oleic acid',3,'months',91.3125,'ref.unit_conversions months->days');

INSERT INTO lit.intervention_components
  (intervention_id, nutrient_code, daily_dose_original_value, daily_dose_original_unit,
   daily_dose_std_value, daily_dose_std_unit, conversion_method) VALUES
 ((SELECT i.intervention_id FROM lit.interventions i JOIN lit.study_arms a USING (arm_id)
   WHERE a.arm_key='epa_4g'),'EPA',4,'g/day',4,'g/day','identity'),
 ((SELECT i.intervention_id FROM lit.interventions i JOIN lit.study_arms a USING (arm_id)
   WHERE a.arm_key='oleic_4g'),'OA',4,'g/day',4,'g/day','identity');

-- MED outcomes, reported by the 2003 primary report only.
-- 36 (SD 10) -> 49 (SD 16) mJ/cm2; standardised to J/m2 via ref.unit_conversions (x10).
INSERT INTO lit.outcomes
  (arm_id, reported_in_study_id, protocol_id, outcome_domain, outcome_name, timepoint_label,
   timepoint_days, value_type, original_value, original_unit, std_value, std_unit,
   conversion_method, dispersion_type, dispersion_value, n_analysed, use_in_synthesis) VALUES
 ((SELECT arm_id FROM lit.study_arms WHERE arm_key='epa_4g'),
  (SELECT study_id FROM lit.studies WHERE pubmed_id='12771037'),
  (SELECT protocol_id FROM lit.uv_protocols WHERE protocol_key='ssr_med'),
  'erythema_threshold','MED','baseline',0,'mean',36,'mJ/cm2',360,'J/m2',
  'ref.unit_conversions mJ/cm2->J/m2','sd',10,21,true),
 ((SELECT arm_id FROM lit.study_arms WHERE arm_key='epa_4g'),
  (SELECT study_id FROM lit.studies WHERE pubmed_id='12771037'),
  (SELECT protocol_id FROM lit.uv_protocols WHERE protocol_key='ssr_med'),
  'erythema_threshold','MED','3 months',91.3125,'mean',49,'mJ/cm2',490,'J/m2',
  'ref.unit_conversions mJ/cm2->J/m2','sd',16,21,true);

-- The 2004 companion reports mechanism, not MED. Different domain, no synthesis clash.
INSERT INTO lit.outcomes
  (arm_id, reported_in_study_id, outcome_domain, outcome_name, timepoint_label,
   value_type, original_value, original_unit, dispersion_type, use_in_synthesis,
   synthesis_exclusion_reason, notes) VALUES
 ((SELECT arm_id FROM lit.study_arms WHERE arm_key='epa_4g'),
  (SELECT study_id FROM lit.studies WHERE pubmed_id='15362934'),
  'inflammatory_mediator','UVB-induced PGE2 in suction blister fluid','3 months',
  'mean',NULL,'ng/ml','none',false,
  'no numeric value in abstract; full text required',
  'Abstract states UVB induction of PGE2 was abolished after EPA');

INSERT INTO lit.value_provenance
  (entity_table, entity_id, field_name, value_class, source_study_id, source_locator,
   extraction_method, extractor, extraction_date, confidence, derivation_note) VALUES
 ('lit.outcomes',(SELECT outcome_id FROM lit.outcomes WHERE timepoint_label='baseline'
    AND outcome_name='MED'),'original_value','reported',
  (SELECT study_id FROM lit.studies WHERE pubmed_id='12771037'),'Abstract',
  'manual','phase2_fixture','2026-08-19','medium',NULL),
 ('lit.outcomes',(SELECT outcome_id FROM lit.outcomes WHERE timepoint_label='3 months'
    AND outcome_name='MED'),'std_value','derived',
  (SELECT study_id FROM lit.studies WHERE pubmed_id='12771037'),'Abstract',
  'manual','phase2_fixture','2026-08-19','medium',
  '49 mJ/cm2 x 10 = 490 J/m2 per ref.unit_conversions');
