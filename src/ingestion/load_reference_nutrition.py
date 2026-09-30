"""Load USDA FoodData Central (SR Legacy) food composition and NHANES intake percentiles.

Both populate schema `ref`. They describe the nutrient landscape the trials sit in; neither
is ever pooled with trial evidence.

FDC nutrient ids below were READ FROM the downloaded nutrient.csv, not assumed. Phase 2
deliberately left ref.nutrients.fdc_nutrient_id NULL rather than guess; this fills it.
"""
from __future__ import annotations

import argparse
import csv
import os
import pathlib
import sys

import numpy as np
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

FDC_DIR = pathlib.Path("data/external/fdc/FoodData_Central_sr_legacy_food_csv_2018-04")
NHANES = pathlib.Path("data/external/nhanes/DR1TOT_L.xpt")

# nutrient_code -> (fdc nutrient id, expected unit)
FDC_MAP = {
    "EPA": (1278, "G"), "DHA": (1272, "G"), "ALA": (1404, "G"), "LA": (1316, "G"),
    "AA": (1406, "G"), "OA": (1268, "G"), "SFA": (1258, "G"), "MUFA": (1292, "G"),
    "PUFA": (1293, "G"), "VIT_C": (1162, "MG"), "VIT_E": (1109, "MG"),
    "BETA_CAROTENE": (1107, "UG"), "LYCOPENE": (1122, "UG"), "LUTEIN": (1123, "UG"),
    "SELENIUM": (1103, "UG"), "ZINC": (1095, "MG"), "VIT_D": (1114, "UG"),
    "VIT_A": (1106, "UG"),
}
UNIT_OUT = {"G": "g/100g", "MG": "mg/100g", "UG": "ug/100g"}

# NHANES DR1TOT variable -> nutrient_code, verified present in Phase 1
NHANES_MAP = {
    "DR1TP205": ("EPA", "g/day"), "DR1TP226": ("DHA", "g/day"),
    "DR1TP183": ("ALA", "g/day"), "DR1TP182": ("LA", "g/day"),
    "DR1TP204": ("AA", "g/day"), "DR1TSFAT": ("SFA", "g/day"),
    "DR1TMFAT": ("MUFA", "g/day"), "DR1TPFAT": ("PUFA", "g/day"),
    "DR1TVC": ("VIT_C", "mg/day"), "DR1TATOC": ("VIT_E", "mg/day"),
    "DR1TBCAR": ("BETA_CAROTENE", "ug/day"), "DR1TLYCO": ("LYCOPENE", "ug/day"),
    "DR1TLZ": ("LUTEIN", "ug/day"), "DR1TSELE": ("SELENIUM", "ug/day"),
    "DR1TZINC": ("ZINC", "mg/day"),
}
SURVEY = "NHANES 2021-2023 (DR1TOT_L, day 1)"


def load_fdc(cur) -> tuple[int, int]:
    # Closed explicitly, like food_nutrient.csv below: these are the multi-hundred-megabyte
    # FoodData Central exports, and this is library code that a long-running process imports.
    with open(FDC_DIR / "food_category.csv") as f:
        cats = {r["id"]: r["description"] for r in csv.DictReader(f)}
    foods = {}
    with open(FDC_DIR / "food.csv") as f:
        for r in csv.DictReader(f):
            foods[r["fdc_id"]] = (int(r["fdc_id"]), r["description"],
                                  cats.get(r.get("food_category_id")))

    by_id = {v[0]: (k, v[1]) for k, v in FDC_MAP.items()}
    rows = []
    with open(FDC_DIR / "food_nutrient.csv") as f:
        for r in csv.DictReader(f):
            nid = r["nutrient_id"]
            if not nid.isdigit():
                continue
            hit = by_id.get(int(nid))
            if not hit or r["fdc_id"] not in foods:
                continue
            code, unit = hit
            try:
                amt = float(r["amount"])
            except (TypeError, ValueError):
                continue
            if amt < 0:
                continue
            rows.append((int(r["fdc_id"]), code, amt, UNIT_OUT[unit]))

    used = {r[0] for r in rows}
    execute_values(cur, """
        INSERT INTO ref.foods (fdc_id, description, food_category) VALUES %s
        ON CONFLICT (fdc_id) DO UPDATE SET description=EXCLUDED.description""",
        [foods[str(i)] for i in used if str(i) in foods], page_size=1000)
    execute_values(cur, """
        INSERT INTO ref.food_nutrients (fdc_id, nutrient_code, amount_per_100g, unit)
        VALUES %s ON CONFLICT (fdc_id, nutrient_code) DO UPDATE
          SET amount_per_100g=EXCLUDED.amount_per_100g""", rows, page_size=2000)

    for code, (fid, _) in FDC_MAP.items():
        cur.execute("UPDATE ref.nutrients SET fdc_nutrient_id=%s WHERE nutrient_code=%s",
                    (fid, code))
    return len(used), len(rows)


# Derived intakes: computed per respondent BEFORE taking percentiles. Summing the percentiles
# of two nutrients is not the percentile of their sum -- for EPA and DHA, whose distributions
# are dominated by whether a person ate fish that day, the difference is material.
DERIVED = {
    "EPA_DHA": (["DR1TP205", "DR1TP226"], "g/day"),
}


def load_nhanes(cur) -> int:
    df = pd.read_sas(NHANES, format="xport")
    n = 0
    for code, (cols, unit) in DERIVED.items():
        if not all(c in df.columns for c in cols):
            continue
        s = sum(pd.to_numeric(df[c], errors="coerce") for c in cols).dropna()
        if s.empty:
            continue
        p = np.percentile(s, [5, 25, 50, 75, 95, 99])
        cur.execute("""
            INSERT INTO ref.population_intake
              (survey, nutrient_code, unit, n_respondents, mean, p05, p25, p50, p75, p95, p99, notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (survey, nutrient_code) DO UPDATE SET
              n_respondents=EXCLUDED.n_respondents, mean=EXCLUDED.mean, p05=EXCLUDED.p05,
              p25=EXCLUDED.p25, p50=EXCLUDED.p50, p75=EXCLUDED.p75, p95=EXCLUDED.p95,
              p99=EXCLUDED.p99, notes=EXCLUDED.notes""",
            (SURVEY, code, unit, int(s.size), float(s.mean()), *[float(x) for x in p],
             "Derived per respondent then summarised; summing separate percentiles would be wrong."))
        n += 1
    for var, (code, unit) in NHANES_MAP.items():
        if var not in df.columns:
            continue
        s = pd.to_numeric(df[var], errors="coerce").dropna()
        if s.empty:
            continue
        p = np.percentile(s, [5, 25, 50, 75, 95, 99])
        cur.execute("""
            INSERT INTO ref.population_intake
              (survey, nutrient_code, unit, n_respondents, mean, p05, p25, p50, p75, p95, p99, notes)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (survey, nutrient_code) DO UPDATE SET
              n_respondents=EXCLUDED.n_respondents, mean=EXCLUDED.mean, p05=EXCLUDED.p05,
              p25=EXCLUDED.p25, p50=EXCLUDED.p50, p75=EXCLUDED.p75, p95=EXCLUDED.p95,
              p99=EXCLUDED.p99""",
            (SURVEY, code, unit, int(s.size), float(s.mean()), *[float(x) for x in p],
             "Single 24-hour recall; understates habitual intake of episodically eaten foods."))
        n += 1
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    a = ap.parse_args(argv)
    conn = psycopg2.connect(a.dsn); conn.autocommit = False
    try:
        with conn.cursor() as cur:
            nf, nn = load_fdc(cur)
            npop = load_nhanes(cur)
        conn.commit()
        print(f"foods: {nf:,}   food-nutrient values: {nn:,}   population nutrients: {npop}")
    except Exception:
        conn.rollback(); raise
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
