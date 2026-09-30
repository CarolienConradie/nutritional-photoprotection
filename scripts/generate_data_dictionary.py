"""Generate docs/data_dictionary.md from the live database, so it cannot drift from the schema.

Queries the catalogue directly rather than reading a TSV dump someone made by hand: a dump
is a snapshot, and a snapshot is the thing that drifts. Run it with no arguments after any
migration.
"""
import argparse
import collections
import datetime
import os
import pathlib
import re

import psycopg2

SCHEMAS = ("lit", "mol", "ref")


def flat(text: str) -> str:
    """Collapse a catalogue comment or constraint body onto one line.

    Both are rendered inline here — table comments as a one-line blockquote, constraint
    bodies inside a code span — and neither survives an embedded newline.
    """
    return re.sub(r"\s+", " ", (text or "").strip())

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
ap.add_argument("--out", default="docs/data_dictionary.md")
_a = ap.parse_args()
OUT = pathlib.Path(_a.out)


def q(sql, params=None):
    with psycopg2.connect(_a.dsn) as conn, conn.cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchall()


# (table, column, type, NOT NULL marker, column comment) in declaration order
cols = [list(r) for r in q("""
    SELECT c.table_schema || '.' || c.table_name, c.column_name, c.data_type,
           CASE WHEN c.is_nullable = 'NO' THEN 'NOT NULL' ELSE '' END,
           coalesce(col_description(format('%%I.%%I', c.table_schema, c.table_name)::regclass,
                                    c.ordinal_position), '')
    FROM information_schema.columns c
    JOIN information_schema.tables t
      ON t.table_schema = c.table_schema AND t.table_name = c.table_name
     AND t.table_type = 'BASE TABLE'
    WHERE c.table_schema = ANY(%s)
    ORDER BY c.table_schema, c.table_name, c.ordinal_position""", (list(SCHEMAS),))]

tdesc = {t: flat(d) for t, d in q("""
    SELECT n.nspname || '.' || c.relname, obj_description(c.oid)
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind = 'r' AND n.nspname = ANY(%s)""", (list(SCHEMAS),)) if d}

enums = dict(q("""
    SELECT t.typname, string_agg(e.enumlabel, ', ' ORDER BY e.enumsortorder)
    FROM pg_type t
    JOIN pg_enum e ON e.enumtypid = t.oid
    JOIN pg_namespace n ON n.oid = t.typnamespace
    WHERE n.nspname = 'ref' GROUP BY 1"""))

checks = collections.defaultdict(list)
for table, name, defn in q("""
    SELECT n.nspname || '.' || rel.relname, con.conname, pg_get_constraintdef(con.oid)
    FROM pg_constraint con
    JOIN pg_class rel ON rel.oid = con.conrelid
    JOIN pg_namespace n ON n.oid = rel.relnamespace
    WHERE con.contype = 'c' AND n.nspname = ANY(%s)""", (list(SCHEMAS),)):
    checks[table].append((name, flat(defn)))

by_table = collections.OrderedDict()
for r in cols:
    if len(r) < 4: continue
    by_table.setdefault(r[0], []).append(r)

TYPE_MAP = {"character varying": "text", "timestamp with time zone": "timestamptz",
            "double precision": "float", "USER-DEFINED": "enum", "ARRAY": "array"}

SECTIONS = [
    ("lit", "Schema `lit` — human literature evidence",
     "The core evidence dataset. Every quantitative claim the project makes traces back here."),
    ("mol", "Schema `mol` — molecular datasets",
     "GEO-derived expression data. Deliberately separate from `lit`: mechanistic evidence "
     "provides biological context and is never pooled with clinical outcomes."),
    ("ref", "Schema `ref` — controlled vocabularies and reference data",
     "Shared vocabularies, the unit-conversion registry, and the join keys to FoodData "
     "Central and NHANES."),
]

lines = [
    "# Data Dictionary",
    "",
    "**Generated from the live schema** by `scripts/generate_data_dictionary.py`. Do not edit by",
    f"hand — regenerate it. Last generated {datetime.datetime.now(datetime.UTC).date().isoformat()} from `db/schema.sql`.",
    "",
    f"{len(by_table)} tables across three schemas. The authoritative definition is `db/schema.sql`;",
    "this file exists so the schema can be read without reading SQL.",
    "",
    "## Reading this document",
    "",
    "* **NOT NULL** on a field is a design statement, not an accident. Where Phase 1 found that a",
    "  missing value would make a record scientifically uninterpretable (UV source, erythema",
    "  scoring method), the column is mandatory.",
    "* **CHECK constraints** are listed per table. They encode the data-quality rules from the",
    "  project brief (impossible ages, negative doses, inconsistent units) at the storage layer,",
    "  so a bad value cannot be written even by a buggy loader.",
    "",
]

for schema, title, blurb in SECTIONS:
    lines += [f"## {title}", "", blurb, ""]
    for table, rows in by_table.items():
        if not table.startswith(schema + "."): continue
        lines += [f"### `{table}`", ""]
        if table in tdesc:
            lines += [f"> {tdesc[table]}", ""]
        lines += ["| Column | Type | Constraint | Notes |", "|---|---|---|---|"]
        for _, col, dtype, nn, cdesc in [(r + [""] * 5)[:5] for r in rows]:
            t = TYPE_MAP.get(dtype, dtype)
            lines.append(f"| `{col}` | {t} | {nn} | {cdesc} |")
        lines.append("")
        if checks.get(table):
            lines += ["**Validation rules:**", ""]
            for name, defn in sorted(checks[table]):
                lines.append(f"* `{name}` — `{defn}`")
            lines.append("")

lines += ["## Enumerated vocabularies", "",
          "Closed vocabularies are PostgreSQL `ENUM` types in schema `ref`, mirrored in",
          "`src/extraction/schemas.py` so extraction can run offline without a database.", ""]
for name, vals in sorted(enums.items()):
    lines += [f"### `ref.{name}`", "", ", ".join(f"`{v}`" for v in vals.split(", ")), ""]

OUT.write_text("\n".join(lines) + "\n")
print(f"wrote {OUT} ({OUT.stat().st_size} bytes, {len(lines)} lines)")
