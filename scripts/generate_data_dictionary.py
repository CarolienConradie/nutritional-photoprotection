"""Generate docs/data_dictionary.md from the live database, so it cannot drift from the schema."""
import csv, collections, datetime, sys, pathlib
SP = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(sys.argv[2])

def load(name):
    with open(SP / name) as f:
        return list(csv.reader(f, delimiter="\t"))

cols = load("columns.tsv")
tdesc = {r[0]: r[1] for r in load("tabledesc.tsv") if len(r) > 1}
enums = {r[0]: r[1] for r in load("enums.tsv") if len(r) > 1}
checks = collections.defaultdict(list)
for r in load("checks.tsv"):
    if len(r) >= 3:
        checks[r[0]].append((r[1], r[2]))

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
    f"hand — regenerate it. Last generated {datetime.date.today().isoformat()} from `db/schema.sql`.",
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
