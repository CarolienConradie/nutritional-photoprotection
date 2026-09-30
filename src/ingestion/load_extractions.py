"""Phase 3: validate extraction JSON and load it into PostgreSQL with provenance.

Every quantity carries a Provenance object through validation, and this loader writes one
lit.value_provenance row per stored field. Unit standardisation goes through
ref.unit_conversions -- never an inline literal -- and a value whose unit has no registry row
is stored with its original unit only, std_value left NULL, and a provenance note saying why.

Idempotent per trial family: an existing family_key is deleted and reloaded.
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import pathlib
import sys
from decimal import Decimal

import psycopg2

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from src.extraction.schemas import TrialFamilyExtraction

log = logging.getLogger("npi.load")
EXTRACTION_DIR = pathlib.Path("data/extraction")


class Converter:
    """Unit standardisation backed entirely by ref.unit_conversions."""

    def __init__(self, cur):
        cur.execute("SELECT from_unit, to_unit, factor, quantity_domain FROM ref.unit_conversions")
        self.by_pair = {(f, t): (Decimal(str(k)), d) for f, t, k, d in cur.fetchall()}
        cur.execute("SELECT nutrient_code, canonical_unit FROM ref.nutrients")
        self.canonical = dict(cur.fetchall())

    def to(self, value, unit, target):
        """Return (std_value, std_unit, method) or (None, None, reason)."""
        if value is None or unit is None or target is None:
            return None, None, None
        if unit == target:
            return value, target, "identity"
        hit = self.by_pair.get((unit, target))
        if not hit:
            return None, None, f"no ref.unit_conversions row for {unit} -> {target}"
        factor, _ = hit
        return float(Decimal(str(value)) * factor), target, f"ref.unit_conversions {unit}->{target}"


class Loader:
    def __init__(self, cur, conv: Converter):
        self.cur, self.conv = cur, conv
        self.prov_rows = 0

    def provenance(self, table, entity_id, field, q, study_id=None, extra_note=None):
        """Write one provenance row for a Quantity-backed field."""
        p = q.provenance
        note = p.derivation_note
        if extra_note:
            note = f"{note}; {extra_note}" if note else extra_note
        # a non-reported class always needs a note; synthesise one if the extra note is absent
        if p.value_class.value not in ("reported", "not_reported") and not note:
            note = "no derivation note supplied by extractor"
        self.cur.execute("""
            INSERT INTO lit.value_provenance
                (entity_table, entity_id, field_name, value_class, source_study_id,
                 source_locator, extraction_method, extractor, extraction_date, confidence,
                 derivation_note, notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (entity_table, entity_id, field_name) DO UPDATE SET
                value_class = EXCLUDED.value_class, derivation_note = EXCLUDED.derivation_note
        """, (table, entity_id, field, p.value_class.value, study_id, p.source_locator,
              p.extraction_method.value, p.extractor, p.extraction_date, p.confidence.value,
              note, p.notes))
        self.prov_rows += 1

    def _purge_family(self, t: TrialFamilyExtraction) -> None:
        """Remove any previous load of this trial so the loader is idempotent.

        lit.value_provenance is keyed generically on (entity_table, entity_id) and therefore
        has no foreign key to the row it describes -- the price of field-level provenance
        across heterogeneous tables. Deletions must clear it explicitly, in dependency order:
        provenance for this family's rows, then the family (which cascades to arms, outcomes
        and protocols), then provenance pointing at its publications, then the publications.
        """
        cur = self.cur
        pmids = [s.pubmed_id for s in t.studies]

        cur.execute("""
            DELETE FROM lit.value_provenance vp
            USING lit.outcomes o
            JOIN lit.study_arms a ON a.arm_id = o.arm_id
            JOIN lit.trial_families tf ON tf.trial_family_id = a.trial_family_id
            WHERE vp.entity_table = 'lit.outcomes' AND vp.entity_id = o.outcome_id
              AND tf.family_key = %s
        """, (t.family_key,))
        cur.execute("""
            DELETE FROM lit.value_provenance vp
            USING lit.intervention_components c
            JOIN lit.interventions i ON i.intervention_id = c.intervention_id
            JOIN lit.study_arms a ON a.arm_id = i.arm_id
            JOIN lit.trial_families tf ON tf.trial_family_id = a.trial_family_id
            WHERE vp.entity_table = 'lit.intervention_components' AND vp.entity_id = c.component_id
              AND tf.family_key = %s
        """, (t.family_key,))
        cur.execute("""
            DELETE FROM lit.value_provenance vp
            USING lit.interventions i
            JOIN lit.study_arms a ON a.arm_id = i.arm_id
            JOIN lit.trial_families tf ON tf.trial_family_id = a.trial_family_id
            WHERE vp.entity_table = 'lit.interventions' AND vp.entity_id = i.intervention_id
              AND tf.family_key = %s
        """, (t.family_key,))

        cur.execute("DELETE FROM lit.trial_families WHERE family_key=%s", (t.family_key,))
        cur.execute("""DELETE FROM lit.value_provenance
                       WHERE source_study_id IN (SELECT study_id FROM lit.studies
                                                 WHERE pubmed_id = ANY(%s))""", (pmids,))
        cur.execute("DELETE FROM lit.studies WHERE pubmed_id = ANY(%s)", (pmids,))

    def load(self, t: TrialFamilyExtraction) -> dict:
        cur = self.cur
        self._purge_family(t)

        cur.execute("""
            INSERT INTO lit.trial_families
                (family_key, family_label, design, research_group, institution, country,
                 registry_id, n_randomised, notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING trial_family_id
        """, (t.family_key, t.family_label, t.design.value, t.research_group, t.institution,
              t.country, t.registry_id, t.n_randomised, t.notes))
        tf_id = cur.fetchone()[0]

        study_ids = {}
        for s in t.studies:
            cur.execute("SELECT record_id FROM lit.records WHERE pubmed_id=%s", (s.pubmed_id,))
            row = cur.fetchone()
            cur.execute("""
                INSERT INTO lit.studies
                    (trial_family_id, record_id, report_role, title, pub_year, journal, doi,
                     pubmed_id, pmcid, open_access, full_text_status, funding_source,
                     conflicts_of_interest, source_url, retrieval_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'abstract_only',%s,%s,%s,%s)
                RETURNING study_id
            """, (tf_id, row[0] if row else None, s.report_role.value, s.title, s.pub_year,
                  s.journal, s.doi, s.pubmed_id, s.pmcid, s.open_access, s.funding_source,
                  s.conflicts_of_interest, f"https://pubmed.ncbi.nlm.nih.gov/{s.pubmed_id}/",
                  dt.datetime.now(dt.UTC).date()))
            study_ids[s.pubmed_id] = cur.fetchone()[0]

        protocol_ids = {}
        for p in t.uv_protocols:
            cur.execute("""
                INSERT INTO lit.uv_protocols
                    (trial_family_id, protocol_key, source_type, erythema_scoring, lamp_model,
                     wavelength_min_nm, wavelength_max_nm, peak_wavelength_nm,
                     reading_time_hours, body_site)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING protocol_id
            """, (tf_id, p.protocol_key, p.source_type.value, p.erythema_scoring.value,
                  p.lamp_model, p.wavelength_min_nm, p.wavelength_max_nm,
                  p.peak_wavelength_nm, p.reading_time_hours, p.body_site))
            protocol_ids[p.protocol_key] = cur.fetchone()[0]

        stats = {"arms": 0, "components": 0, "outcomes": 0, "unconverted": 0}

        for a in t.arms:
            cur.execute("""
                INSERT INTO lit.study_arms
                    (trial_family_id, arm_key, arm_label, arm_role, n_allocated, n_analysed,
                     n_male, n_female, mean_age, sd_age, fitzpatrick_reported, fitzpatrick_min,
                     fitzpatrick_max, population_type, notes)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING arm_id
            """, (tf_id, a.arm_key, a.arm_label, a.arm_role.value, a.n_allocated, a.n_analysed,
                  a.n_male, a.n_female, a.mean_age, a.sd_age, a.fitzpatrick_reported,
                  a.fitzpatrick_min, a.fitzpatrick_max, a.population_type.value, a.notes))
            arm_id = cur.fetchone()[0]
            stats["arms"] += 1

            if a.intervention:
                iv = a.intervention
                dur_days = dur_method = None
                if iv.duration and iv.duration.value is not None:
                    dur_days, _, dur_method = self.conv.to(iv.duration.value, iv.duration.unit, "days")
                cur.execute("""
                    INSERT INTO lit.interventions
                        (arm_id, intervention_type, product_name, manufacturer, delivery_format,
                         duration_value, duration_unit, duration_days, duration_conversion_method,
                         compliance_method, notes)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING intervention_id
                """, (arm_id, iv.intervention_type.value, iv.product_name, iv.manufacturer,
                      iv.delivery_format,
                      iv.duration.value if iv.duration else None,
                      iv.duration.unit if iv.duration else None,
                      dur_days, dur_method, iv.compliance_method, iv.notes))
                iv_id = cur.fetchone()[0]
                if iv.duration:
                    self.provenance("lit.interventions", iv_id, "duration_value", iv.duration)

                for c in iv.components:
                    d = c.daily_dose
                    std_v = std_u = method = None
                    if d and d.value is not None:
                        target = self.conv.canonical.get(c.nutrient_code)
                        std_v, std_u, method = self.conv.to(d.value, d.unit, target)
                        if std_v is None:
                            stats["unconverted"] += 1
                    cur.execute("""
                        INSERT INTO lit.intervention_components
                            (intervention_id, nutrient_code, is_active_ingredient,
                             daily_dose_original_value, daily_dose_original_unit,
                             daily_dose_std_value, daily_dose_std_unit, conversion_method, notes)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING component_id
                    """, (iv_id, c.nutrient_code, c.is_active_ingredient,
                          d.value if d else None, d.unit if d else None,
                          std_v, std_u, method, c.notes))
                    comp_id = cur.fetchone()[0]
                    stats["components"] += 1
                    if d:
                        self.provenance("lit.intervention_components", comp_id,
                                        "daily_dose_original_value", d,
                                        extra_note=None if std_v is not None else method)

            for o in a.outcomes:
                q = o.quantity
                std_v = std_u = method = None
                if q.value is not None and o.outcome_domain.value == "erythema_threshold" \
                        and q.unit in ("mJ/cm2", "J/cm2", "SED", "J/m2"):
                    std_v, std_u, method = self.conv.to(q.value, q.unit, "J/m2")
                cur.execute("""
                    INSERT INTO lit.outcomes
                        (arm_id, reported_in_study_id, protocol_id, outcome_domain, outcome_name,
                         timepoint_label, timepoint_days, value_type, original_value,
                         original_unit, std_value, std_unit, conversion_method, dispersion_type,
                         dispersion_value, ci_low, ci_high, n_analysed, p_value,
                         p_value_operator, comparison, use_in_synthesis,
                         synthesis_exclusion_reason)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    RETURNING outcome_id
                """, (arm_id, study_ids[o.reported_in_pmid],
                      protocol_ids.get(o.protocol_key) if o.protocol_key else None,
                      o.outcome_domain.value, o.outcome_name, o.timepoint_label, o.timepoint_days,
                      o.value_type.value, q.value, q.unit, std_v, std_u, method,
                      o.dispersion_type.value, o.dispersion_value, o.ci_low, o.ci_high,
                      o.n_analysed, o.p_value, o.p_value_operator, o.comparison,
                      o.use_in_synthesis, o.synthesis_exclusion_reason))
                out_id = cur.fetchone()[0]
                stats["outcomes"] += 1
                self.provenance("lit.outcomes", out_id, "original_value", q,
                                study_id=study_ids[o.reported_in_pmid])
        return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    ap.add_argument("--dir", default=str(EXTRACTION_DIR))
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    files = sorted(pathlib.Path(args.dir).glob("*.json"))
    if not files:
        log.error("no extraction files in %s", args.dir)
        return 1

    trials, errors = [], 0
    for f in files:
        try:
            trials.append(TrialFamilyExtraction.model_validate_json(f.read_text()))
        # pydantic's ValidationError subclasses ValueError; an unreadable file is OSError.
        except (OSError, ValueError) as exc:
            log.error("VALIDATION FAILED %s: %s", f.name, exc)
            errors += 1
    if errors:
        log.error("%d file(s) failed validation; nothing loaded", errors)
        return 1
    log.info("validated %d trial families", len(trials))

    conn = psycopg2.connect(args.dsn)
    conn.autocommit = False
    totals = {"arms": 0, "components": 0, "outcomes": 0, "unconverted": 0}
    try:
        with conn.cursor() as cur:
            loader = Loader(cur, Converter(cur))
            for t in trials:
                s = loader.load(t)
                for k in totals:
                    totals[k] += s[k]
                log.info("loaded %-18s arms=%d components=%d outcomes=%d",
                         t.family_key, s["arms"], s["components"], s["outcomes"])
        conn.commit()
        log.info("totals: %s, provenance rows=%d", totals, loader.prov_rows)
    except Exception:
        conn.rollback()
        log.exception("load failed; database rolled back")
        return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
