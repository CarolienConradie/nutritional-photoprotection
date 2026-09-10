-- Phase 8: food composition (USDA FoodData Central SR Legacy) and population dietary
-- context (NHANES). Both are REFERENCE data: they describe the nutrient landscape the
-- trials sit in, and are never mixed with trial evidence in lit.

CREATE TABLE IF NOT EXISTS ref.foods (
    fdc_id        integer PRIMARY KEY,
    description   text NOT NULL,
    food_category text,
    data_source   text NOT NULL DEFAULT 'USDA FoodData Central SR Legacy 2018-04'
);

CREATE TABLE IF NOT EXISTS ref.food_nutrients (
    fdc_id            integer NOT NULL REFERENCES ref.foods(fdc_id) ON DELETE CASCADE,
    nutrient_code     text    NOT NULL REFERENCES ref.nutrients(nutrient_code),
    amount_per_100g   numeric NOT NULL,
    unit              text    NOT NULL,
    PRIMARY KEY (fdc_id, nutrient_code),
    CONSTRAINT food_nutrient_nonneg CHECK (amount_per_100g >= 0)
);
CREATE INDEX IF NOT EXISTS food_nutrients_by_nutrient
    ON ref.food_nutrients (nutrient_code, amount_per_100g DESC);

-- Population intake distributions. Percentiles rather than raw rows: the point is to place
-- clinical trial doses on the distribution of ordinary eating, not to re-analyse NHANES.
CREATE TABLE IF NOT EXISTS ref.population_intake (
    survey        text NOT NULL,
    nutrient_code text NOT NULL REFERENCES ref.nutrients(nutrient_code),
    unit          text NOT NULL,
    n_respondents integer NOT NULL,
    mean          numeric,
    p05 numeric, p25 numeric, p50 numeric, p75 numeric, p95 numeric, p99 numeric,
    notes         text,
    PRIMARY KEY (survey, nutrient_code)
);

COMMENT ON TABLE ref.population_intake IS
  'NHANES intake percentiles. Single-day recall understates habitual intake of episodically
   eaten foods such as oily fish, so p95/p99 for EPA and DHA should be read as a lower bound.';
-- The NHANES loader derives EPA_DHA per respondent before taking percentiles (summing the
-- separate percentiles of EPA and DHA is not the percentile of their sum), then writes it to
-- ref.population_intake -- which the foreign key above requires to exist in ref.nutrients
-- first. It is deliberately left without an nhanes_variable: no single NHANES column reports
-- it, which is the whole reason it is derived.
INSERT INTO ref.nutrients (nutrient_code, display_name, nutrient_class, canonical_unit, synonyms)
VALUES ('EPA_DHA','EPA + DHA (long-chain omega-3)','omega3_pufa','g/day',ARRAY[]::text[])
ON CONFLICT (nutrient_code) DO NOTHING;
