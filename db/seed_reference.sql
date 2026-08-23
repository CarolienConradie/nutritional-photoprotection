-- =====================================================================================
-- Reference/vocabulary seed data.
--
-- NHANES variable names below were verified empirically in Phase 1 against the
-- downloaded DR1TOT_L.xpt (all 19 present). FDC nutrient ids are deliberately left NULL:
-- they have NOT been verified against a downloaded FoodData Central release, and guessing
-- them would be exactly the kind of unearned precision this project is meant to avoid.
-- Phase 3 must populate them from the FDC nutrient.csv and record that as provenance.
-- =====================================================================================

INSERT INTO ref.nutrients (nutrient_code, display_name, nutrient_class, canonical_unit, nhanes_variable, synonyms) VALUES
 ('EPA','Eicosapentaenoic acid (20:5 n-3)','omega3_pufa','g/day','DR1TP205',ARRAY['EPA','20:5n-3','icosapentaenoic']),
 ('DHA','Docosahexaenoic acid (22:6 n-3)','omega3_pufa','g/day','DR1TP226',ARRAY['DHA','22:6n-3']),
 ('DPA','Docosapentaenoic acid (22:5 n-3)','omega3_pufa','g/day','DR1TP225',ARRAY['DPA','22:5n-3']),
 ('ALA','Alpha-linolenic acid (18:3 n-3)','omega3_pufa','g/day','DR1TP183',ARRAY['ALA','18:3n-3','alpha-linolenic']),
 ('LA','Linoleic acid (18:2 n-6)','omega6_pufa','g/day','DR1TP182',ARRAY['LA','18:2n-6','linoleic']),
 ('AA','Arachidonic acid (20:4 n-6)','omega6_pufa','g/day','DR1TP204',ARRAY['AA','ARA','20:4n-6','arachidonic']),
 ('GLA','Gamma-linolenic acid (18:3 n-6)','omega6_pufa','g/day',NULL,ARRAY['GLA','18:3n-6']),
 ('OA','Oleic acid (18:1)','mufa','g/day',NULL,ARRAY['OA','18:1','oleic']),
 ('SFA','Total saturated fatty acids','saturated_fat','g/day','DR1TSFAT',ARRAY['saturated fat','SFA']),
 ('MUFA','Total monounsaturated fatty acids','mufa','g/day','DR1TMFAT',ARRAY['MUFA']),
 ('PUFA','Total polyunsaturated fatty acids','pufa','g/day','DR1TPFAT',ARRAY['PUFA']),
 ('TOTAL_FAT','Total fat','fat','g/day','DR1TTFAT',ARRAY['total fat']),
 ('VIT_C','Vitamin C (ascorbic acid)','vitamin','mg/day','DR1TVC',ARRAY['ascorbic acid','vitamin C']),
 ('VIT_E','Vitamin E (alpha-tocopherol)','vitamin','mg/day','DR1TATOC',ARRAY['alpha-tocopherol','vitamin E']),
 ('VIT_D','Vitamin D (D2+D3)','vitamin','ug/day',NULL,ARRAY['cholecalciferol','vitamin D3']),
 ('BETA_CAROTENE','Beta-carotene','carotenoid','ug/day','DR1TBCAR',ARRAY['beta-carotene','b-carotene']),
 ('LYCOPENE','Lycopene','carotenoid','ug/day','DR1TLYCO',ARRAY['lycopene']),
 ('LUTEIN','Lutein + zeaxanthin','carotenoid','ug/day','DR1TLZ',ARRAY['lutein','zeaxanthin']),
 ('ASTAXANTHIN','Astaxanthin','carotenoid','mg/day',NULL,ARRAY['astaxanthin']),
 ('SELENIUM','Selenium','mineral','ug/day','DR1TSELE',ARRAY['selenium','Se']),
 ('ZINC','Zinc','mineral','mg/day','DR1TZINC',ARRAY['zinc','Zn']),
 ('NICOTINAMIDE','Nicotinamide','vitamin','mg/day',NULL,ARRAY['nicotinamide','niacinamide']),
 ('POLYPHENOL','Total polyphenols','polyphenol','mg/day',NULL,ARRAY['polyphenols']),
 ('CATECHIN','Green tea catechins','polyphenol','mg/day',NULL,ARRAY['EGCG','catechins']),
 ('FLAVANOL','Cocoa flavanols','polyphenol','mg/day',NULL,ARRAY['flavanols']),
 ('POLYPODIUM','Polypodium leucotomos extract','botanical','mg/day',NULL,ARRAY['PLE','Fernblock'])
ON CONFLICT (nutrient_code) DO NOTHING;

-- Unit conversions. Note there is deliberately NO row converting MED to anything:
-- MED is a person-and-lamp-specific threshold, not a transferable physical unit.
INSERT INTO ref.unit_conversions (from_unit, to_unit, factor, quantity_domain, method_note) VALUES
 ('mg','g',0.001,'mass','SI prefix'),
 ('ug','g',0.000001,'mass','SI prefix'),
 ('g','g',1,'mass','identity'),
 ('mg/day','g/day',0.001,'mass','SI prefix'),
 ('ug/day','g/day',0.000001,'mass','SI prefix'),
 ('mg/cm2','g/cm2',0.001,'mass','SI prefix'),
 -- UV dose. 1 mJ/cm2 = 1e-3 J / 1e-4 m2 = 10 J/m2.
 ('mJ/cm2','J/m2',10,'uv_dose','1 mJ/cm2 = 10 J/m2'),
 ('J/cm2','J/m2',10000,'uv_dose','1 J/cm2 = 10000 J/m2'),
 ('J/m2','J/m2',1,'uv_dose','identity'),
 ('SED','J/m2',100,'uv_dose','1 standard erythema dose = 100 J/m2 erythemally weighted (CIE)'),
 -- Duration
 ('weeks','days',7,'duration','exact'),
 ('months','days',30.4375,'duration','mean Gregorian month; approximation, flag as derived'),
 ('years','days',365.25,'duration','mean Julian year; approximation, flag as derived'),
 ('days','days',1,'duration','identity'),
 -- Vitamin IU conversions are FORM-DEPENDENT. Separate source units, never one factor.
 ('IU_d_alpha_tocopherol','mg',0.67,'mass','natural RRR-alpha-tocopherol; 1 IU = 0.67 mg'),
 ('IU_dl_alpha_tocopherol','mg',0.45,'mass','synthetic all-rac-alpha-tocopherol; 1 IU = 0.45 mg'),
 ('IU_vitamin_D','ug',0.025,'mass','1 IU vitamin D = 0.025 ug cholecalciferol'),
 ('IU_beta_carotene','ug',0.6,'mass','1 IU = 0.6 ug beta-carotene')
ON CONFLICT (from_unit, to_unit) DO NOTHING;

INSERT INTO ref.exclusion_reasons (reason_code, label, stage, description) VALUES
 ('animal_study','Animal study','title_abstract','Non-human in-vivo evidence only'),
 ('cell_only','Cell or tissue model only','title_abstract','In vitro / reconstructed skin only'),
 ('no_uv_outcome','No UV outcome','title_abstract','No erythema, MED or UV-response endpoint'),
 ('no_nutritional_exposure','No nutritional exposure','title_abstract','No dietary or supplement exposure'),
 ('topical_route','Topical route only','title_abstract','Applied to skin rather than ingested; outside dietary scope'),
 ('review_article','Review or non-primary','title_abstract','Review, editorial, comment or letter'),
 ('duplicate_record','Duplicate record','title_abstract','Same record retrieved more than once'),
 ('route_unclear','Route of administration unclear','title_abstract','Cannot determine oral vs topical from abstract'),
 ('companion_publication','Companion publication of an included trial','full_text','Same trial already represented; retained for mechanistic outcomes only'),
 ('insufficient_outcome_data','Insufficient outcome data','full_text','No extractable point estimate or dispersion'),
 ('no_full_text_access','Full text unobtainable','full_text','Paywalled and not obtainable; documented as an access limitation'),
 ('wrong_population','Wrong population','full_text','Population does not match the review question'),
 ('confounded_intervention','Confounded multi-component intervention','full_text','Effect cannot be attributed to the nutrient of interest; sensitivity analysis only')
ON CONFLICT (reason_code) DO NOTHING;

-- ---------------------------------------------------------------------------------------
-- Completion of the mass conversion matrix (added Phase 3).
-- The original set only converted DOWNWARD to grams. Carotenoids use ug/day as their
-- canonical unit, so a dose reported in g/day or mg/day had no path and the loader
-- correctly left it unstandardised rather than guessing. Both directions are now present.
-- ---------------------------------------------------------------------------------------
INSERT INTO ref.unit_conversions (from_unit, to_unit, factor, quantity_domain, method_note) VALUES
 ('g/day','mg/day',1000,'mass','SI prefix'),
 ('g/day','ug/day',1000000,'mass','SI prefix'),
 ('mg/day','ug/day',1000,'mass','SI prefix'),
 ('ug/day','mg/day',0.001,'mass','SI prefix'),
 ('g','mg',1000,'mass','SI prefix'),
 ('g','ug',1000000,'mass','SI prefix'),
 ('mg','ug',1000,'mass','SI prefix'),
 ('ug','mg',0.001,'mass','SI prefix'),
 ('mg/day','mg/day',1,'mass','identity'),
 ('ug/day','ug/day',1,'mass','identity'),
 ('IU_vitamin_D/day','ug/day',0.025,'mass','1 IU vitamin D = 0.025 ug cholecalciferol'),
 ('IU_beta_carotene/day','ug/day',0.6,'mass','1 IU = 0.6 ug beta-carotene'),
 ('IU_d_alpha_tocopherol/day','mg/day',0.67,'mass','natural RRR-alpha-tocopherol'),
 ('IU_dl_alpha_tocopherol/day','mg/day',0.45,'mass','synthetic all-rac-alpha-tocopherol')
ON CONFLICT (from_unit, to_unit) DO NOTHING;

-- Added Phase 3b, required by the antioxidant extractions.
INSERT INTO ref.nutrients (nutrient_code, display_name, nutrient_class, canonical_unit, synonyms) VALUES
 ('VIT_A','Vitamin A (retinol equivalents)','vitamin','ug/day',ARRAY['retinol','vitamin A']),
 ('SOD','Superoxide dismutase (melon concentrate)','botanical','mg/day',ARRAY['SOD','melon concentrate'])
ON CONFLICT (nutrient_code) DO NOTHING;
