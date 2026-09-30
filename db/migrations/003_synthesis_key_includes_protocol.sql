-- =====================================================================================
-- The anti-double-counting index left the UV protocol out of its key.
--
-- outcomes_one_synthesis_row_per_arm_measure was UNIQUE on
--   (arm_id, outcome_domain, outcome_name, timepoint_label) WHERE use_in_synthesis
--
-- which is right about companion publications -- two papers reporting the same arm's MED
-- at the same timepoint still cannot both enter the synthesis set -- but it also collides
-- on a case that is not double-counting at all: one arm measured under two different UV
-- protocols at the same timepoint. A trial irradiating with both solar-simulated radiation
-- and a narrowband UVB source, and reporting an MED for each, could only ever enter one of
-- them into the synthesis, silently.
--
-- protocol_id joins the key. lit.outcomes.protocol_id is nullable in general but NOT NULL
-- in practice for erythema thresholds, which the outcome_erythema_needs_protocol constraint
-- already guarantees -- and those are the only rows that reach the synthesis set. Adding a
-- column to a unique key only ever permits more rows, so no existing row is invalidated.
-- =====================================================================================

DROP INDEX IF EXISTS lit.outcomes_one_synthesis_row_per_arm_measure;

CREATE UNIQUE INDEX outcomes_one_synthesis_row_per_arm_measure
    ON lit.outcomes (arm_id, outcome_domain, outcome_name, timepoint_label, protocol_id)
    WHERE use_in_synthesis;

COMMENT ON INDEX lit.outcomes_one_synthesis_row_per_arm_measure IS
  'Anti-double-counting guard: two companion publications reporting the same measure for the
   same arm, timepoint and UV protocol cannot both be flagged into the synthesis set. The
   protocol is part of the key so that one arm measured under two genuinely different UV
   sources is not mistaken for the same measurement twice.';
