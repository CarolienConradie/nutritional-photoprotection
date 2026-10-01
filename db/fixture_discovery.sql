-- =====================================================================================
-- Fixture: a miniature discovery corpus -- search queries, records and title/abstract
-- screening decisions.
--
-- Why this exists: tests/test_schema_integrity.py::test_prisma_balances asserts that
-- includes plus exclusions account for every screened record. Without any screening data
-- it skipped, so the one test that guards the PRISMA arithmetic never ran in CI. The real
-- corpus is 2,117 records fetched over the network from NCBI and is not committed, so this
-- stands in for it: the same shape, small enough to read, and deliberately containing the
-- cases that matter.
--
-- These are real PMIDs with real titles, but the screening decisions here are illustrative
-- fixture data, not the project's curated judgements. Nothing in reports/generated/ is
-- derived from this file.
-- =====================================================================================

INSERT INTO lit.search_queries
  (query_id, source, query_string, executed_at, total_hits, retrieved) VALUES
 -- retrieved = total_hits, so truncated computes to false
 ('fx_q01_med_omega3', 'pubmed',
  '"minimal erythema dose"[tiab] AND (omega-3[tiab] OR EPA[tiab])',
  '2026-01-01T00:00:00Z', 4, 4),
 -- retrieved < total_hits, so truncated computes to true: PRISMA must disclose this one
 ('fx_q02_capped', 'pubmed',
  '(erythema[tiab] OR sunburn[tiab]) AND supplement*[tiab] AND humans[mh]',
  '2026-01-01T00:00:00Z', 917, 2);

INSERT INTO lit.records
  (pubmed_id, doi, title, journal, pub_year, publication_types, retrieval_date, source_url) VALUES
 ('12771037', '10.1093/carcin/bgg038',
  'Effect of eicosapentaenoic acid on UVR-related cancer risk in humans',
  'Carcinogenesis', 2003, ARRAY['Journal Article','Clinical Trial'], '2026-01-01',
  'https://pubmed.ncbi.nlm.nih.gov/12771037/'),
 ('23364005', '10.3945/ajcn.112.049494',
  'RCT of oral omega-3 PUFA in SSR-induced suppression of cutaneous immune responses',
  'Am J Clin Nutr', 2013, ARRAY['Journal Article','Randomized Controlled Trial'], '2026-01-01',
  'https://pubmed.ncbi.nlm.nih.gov/23364005/'),
 ('26178731', '10.3945/ajcn.114.107995',
  'A randomized controlled trial of green tea catechins in protection against UV radiation',
  'Am J Clin Nutr', 2015, ARRAY['Journal Article','Randomized Controlled Trial'], '2026-01-01',
  'https://pubmed.ncbi.nlm.nih.gov/26178731/'),
 -- excluded: a review
 ('31601842', '10.1039/c9pp00265k',
  'Nutritional photoprotection: a review of oral agents',
  'Photochem Photobiol Sci', 2019, ARRAY['Journal Article','Review'], '2026-01-01',
  'https://pubmed.ncbi.nlm.nih.gov/31601842/'),
 -- excluded: animal study
 ('9448204', '10.1016/s0190-9622(98)70537-7',
  'Topical or oral Polypodium leucotomos prevents acute sunburn in hairless mice',
  'J Am Acad Dermatol', 1998, ARRAY['Journal Article'], '2026-01-01',
  'https://pubmed.ncbi.nlm.nih.gov/9448204/'),
 -- excluded: topical route
 ('27885783', '10.1111/jocd.12295',
  'Protective effects of a topical blend on ultraviolet radiation-induced erythema',
  'J Cosmet Dermatol', 2016, ARRAY['Journal Article'], '2026-01-01',
  'https://pubmed.ncbi.nlm.nih.gov/27885783/');

INSERT INTO lit.search_results (query_id, record_id)
SELECT 'fx_q01_med_omega3', record_id FROM lit.records
 WHERE pubmed_id IN ('12771037', '23364005', '26178731', '31601842');
INSERT INTO lit.search_results (query_id, record_id)
SELECT 'fx_q02_capped', record_id FROM lit.records
 WHERE pubmed_id IN ('9448204', '27885783');

-- Every screened record carries exactly one title/abstract decision, and every exclusion
-- names a reason: schema constraint screening_exclusion_needs_reason.
INSERT INTO lit.screening_decisions
  (record_id, stage, decision, reason_code, screener, evidence_terms)
SELECT r.record_id, 'title_abstract', d.decision, d.reason_code, 'rule_based_v1',
       d.evidence::jsonb
FROM lit.records r
JOIN (VALUES
  ('12771037', 'include'::ref.screening_decision, NULL,
   '{"med":["minimal erythema dose"],"nutrient":["eicosapentaenoic"]}'),
  ('23364005', 'include'::ref.screening_decision, NULL,
   '{"med":["erythema"],"nutrient":["omega-3","PUFA"]}'),
  ('26178731', 'include'::ref.screening_decision, NULL,
   '{"med":["erythema"],"nutrient":["catechin","green tea"]}'),
  ('31601842', 'exclude'::ref.screening_decision, 'review_article',
   '{"pubtype":["Review"]}'),
  ('9448204',  'exclude'::ref.screening_decision, 'animal_study',
   '{"animal":["hairless mice"]}'),
  ('27885783', 'exclude'::ref.screening_decision, 'topical_route',
   '{"topical":["topical"]}')
) AS d(pmid, decision, reason_code, evidence) ON d.pmid = r.pubmed_id;
