-- Real data exposed a flaw: an interquartile range is two bounds, not one number.
-- The original constraint grouped 'iqr' with sd/se and demanded a single dispersion_value,
-- which cannot represent "median 28, IQR 20-28" (PMID 26178731, green tea catechins RCT).
-- 'iqr' now takes ci_low/ci_high like ci95 and range.
ALTER TABLE lit.outcomes DROP CONSTRAINT IF EXISTS outcome_disp_pairs;
ALTER TABLE lit.outcomes ADD CONSTRAINT outcome_disp_pairs CHECK (
    CASE dispersion_type
        WHEN 'none'  THEN dispersion_value IS NULL AND ci_low IS NULL AND ci_high IS NULL
        WHEN 'ci95'  THEN ci_low IS NOT NULL AND ci_high IS NOT NULL
        WHEN 'range' THEN ci_low IS NOT NULL AND ci_high IS NOT NULL
        WHEN 'iqr'   THEN ci_low IS NOT NULL AND ci_high IS NOT NULL
        ELSE dispersion_value IS NOT NULL          -- sd, se
    END);
