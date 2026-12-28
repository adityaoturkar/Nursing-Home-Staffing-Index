"""Load the raw CSV files into DuckDB and build clean, typed tables.

Tables:
  raw_pbj_daily   every PBJ column as text, exactly as downloaded
  pbj_daily       typed version, with county code, nurse-hour totals and flags
  provider_info   Provider Information, every column as text

Only the configured states are kept (see settings.py / nhindex.toml).
  state_fips      state abbreviation -> 2-digit FIPS code
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

from .settings import STATE_FIPS, sql_list

# ---------------------------------------------------------------------------
# Which PBJ columns count as nurse hours.
#
# These are the 8 nursing job categories CMS itself adds up for "total nurse
# staffing" on Care Compare. Each has a total column (Hrs_X) plus an employee
# (_emp) and contract (_ctr) split. We add the totals only: adding _emp and
# _ctr as well would count every hour twice. The _ctr columns are kept for the
# later "agency use" signal.
# ---------------------------------------------------------------------------
NURSE_HOUR_GROUPS: dict[str, list[str]] = {
    "rn": ["Hrs_RNDON", "Hrs_RNadmin", "Hrs_RN"],
    "lpn": ["Hrs_LPNadmin", "Hrs_LPN"],
    "aide": ["Hrs_CNA", "Hrs_NAtrn", "Hrs_MedAide"],
}
NURSE_HOUR_COLUMNS = [c for cols in NURSE_HOUR_GROUPS.values() for c in cols]

# Two totals are tracked side by side:
#   nurse_with_admin_hours  all 8 categories (CMS's "total nurse staffing")
#   nurse_hands_on_hours    without the director of nursing and admin nurses,
#                           who mostly work weekdays and do little direct care
#                           (LTCCC calls this "nurse care staff")
# nurse_admin_hours is the difference:
#   nurse_with_admin_hours = nurse_hands_on_hours + nurse_admin_hours.
#
# Column names follow <role>_<scope>_hours. "with_admin" includes the director
# of nursing and admin nurses; "hands_on" leaves them out. Aides have no admin
# category, so they only get a hands_on column.
ADMIN_COLUMNS = ["Hrs_RNDON", "Hrs_RNadmin", "Hrs_LPNadmin"]
HANDS_ON_GROUPS: dict[str, list[str]] = {
    group: [c for c in cols if c not in ADMIN_COLUMNS] for group, cols in NURSE_HOUR_GROUPS.items()
}
HANDS_ON_COLUMNS = [c for cols in HANDS_ON_GROUPS.values() for c in cols]
ALL_HOUR_COLUMNS = [f"{c}{s}" for c in NURSE_HOUR_COLUMNS for s in ("", "_emp", "_ctr")]

# Extreme-value thresholds, in hours per resident per day (HPRD). CMS drops
# facility-quarters outside these ranges from its staffing ratings; we only
# flag them, at the daily level.
HPRD_HIGH = 12.0
HPRD_LOW = 1.5
AIDE_HPRD_HIGH = 5.25
PARTS_TOLERANCE = 0.01  # hours: total vs employee + contract

FLAG_RULES: dict[str, str] = {
    "flag_census_zero": "census IS NULL OR census = 0",
    "flag_no_nurse_hours": "census > 0 AND nurse_with_admin_hours = 0",
    "flag_hprd_high": f"census > 0 AND nurse_with_admin_hours / census > {HPRD_HIGH}",
    "flag_hprd_low": (
        f"census > 0 AND nurse_with_admin_hours > 0"
        f" AND nurse_with_admin_hours / census < {HPRD_LOW}"
    ),
    "flag_aide_hprd_high": f"census > 0 AND aide_hands_on_hours / census > {AIDE_HPRD_HIGH}",
    "flag_negative_hours": " OR ".join(f"{c.lower()} < 0" for c in ALL_HOUR_COLUMNS),
    "flag_parts_mismatch": " OR ".join(
        f"abs({c.lower()} - {c.lower()}_emp - {c.lower()}_ctr) > {PARTS_TOLERANCE}"
        for c in NURSE_HOUR_COLUMNS
    ),
    "flag_bad_value": " OR ".join(
        ["census IS NULL", "work_date IS NULL"] + [f"{c.lower()} IS NULL" for c in ALL_HOUR_COLUMNS]
    ),
}


def connect(path: Path | str = ":memory:") -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path))


def load_raw_pbj(con, csv_paths: list[Path], states: tuple[str, ...]) -> None:
    files = ", ".join(f"'{Path(p).as_posix()}'" for p in csv_paths)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw_pbj_daily AS
        SELECT *,
               regexp_extract(filename, '(\\d{{4}}Q[1-4])', 1) AS source_quarter
        FROM read_csv([{files}], header = true, all_varchar = true,
                      union_by_name = true, filename = true)
        WHERE STATE IN ({sql_list(states)})
    """)


def load_provider_info(con, csv_path: Path, states: tuple[str, ...]) -> None:
    con.execute(f"""
        CREATE OR REPLACE TABLE provider_info AS
        SELECT "CMS Certification Number (CCN)" AS provnum, *
        FROM read_csv('{Path(csv_path).as_posix()}', header = true, all_varchar = true)
        WHERE "State" IN ({sql_list(states)})
    """)


def build_pbj_daily(con) -> None:
    con.execute("CREATE OR REPLACE TABLE state_fips (state VARCHAR, state_fips VARCHAR)")
    con.executemany("INSERT INTO state_fips VALUES (?, ?)", list(STATE_FIPS.items()))

    hours = ",\n".join(f"TRY_CAST(r.{c} AS DOUBLE) AS {c.lower()}" for c in ALL_HOUR_COLUMNS)
    with_admin_sums = ",\n".join(
        f"{' + '.join(c.lower() for c in cols)} AS {name}_with_admin_hours"
        for name, cols in NURSE_HOUR_GROUPS.items()
        if any(c in ADMIN_COLUMNS for c in cols)
    )
    with_admin = " + ".join(c.lower() for c in NURSE_HOUR_COLUMNS)
    with_admin_ctr = " + ".join(f"{c.lower()}_ctr" for c in NURSE_HOUR_COLUMNS)
    hands_on_sums = ",\n".join(
        f"{' + '.join(c.lower() for c in cols)} AS {name}_hands_on_hours"
        for name, cols in HANDS_ON_GROUPS.items()
    )
    hands_on = " + ".join(c.lower() for c in HANDS_ON_COLUMNS)
    hands_on_ctr = " + ".join(f"{c.lower()}_ctr" for c in HANDS_ON_COLUMNS)
    admin = " + ".join(c.lower() for c in ADMIN_COLUMNS)
    flags = ",\n".join(f"coalesce({rule}, false) AS {name}" for name, rule in FLAG_RULES.items())
    reasons = ", ".join(f"CASE WHEN {n} THEN '{n.removeprefix('flag_')}' END" for n in FLAG_RULES)

    con.execute(f"""
        CREATE OR REPLACE TABLE pbj_daily AS
        WITH typed AS (
            SELECT
                r.PROVNUM                                   AS provnum,
                r.PROVNAME                                  AS provname,
                r.CITY                                      AS city,
                r.STATE                                     AS state,
                r.COUNTY_NAME                               AS county_name,
                lpad(r.COUNTY_FIPS, 3, '0')                 AS county_fips3,
                s.state_fips || lpad(r.COUNTY_FIPS, 3, '0') AS county_fips5,
                r.CY_Qtr                                    AS quarter,
                r.source_quarter,
                TRY_CAST(TRY_STRPTIME(r.WorkDate, '%Y%m%d') AS DATE) AS work_date,
                TRY_CAST(r.MDScensus AS INTEGER)           AS census,
                {hours}
            FROM raw_pbj_daily r
            LEFT JOIN state_fips s ON s.state = r.STATE
        ),
        totals AS (
            SELECT *,
                   {with_admin_sums},
                   {hands_on_sums},
                   {with_admin} AS nurse_with_admin_hours,
                   {hands_on} AS nurse_hands_on_hours,
                   {admin} AS nurse_admin_hours,
                   {with_admin_ctr} AS nurse_with_admin_hours_ctr,
                   {hands_on_ctr} AS nurse_hands_on_hours_ctr
            FROM typed
        ),
        flagged AS (
            SELECT *, {flags} FROM totals
        )
        SELECT *,
               ({' OR '.join(FLAG_RULES)}) AS flag_any,
               list_filter([{reasons}], lambda x: x IS NOT NULL) AS flag_reasons
        FROM flagged
    """)


_PBJ_FILE = re.compile(r"pbj_nurse_([A-Z]{2})_(\d{4}Q[1-4])\.csv")


def select_pbj_files(raw_dir: Path, states: tuple[str, ...], n_quarters: int) -> list[Path]:
    """The newest n quarters' files for each configured state.

    Every state must have every one of those quarters, so that no state is
    quietly compared over a different period from the others.
    """
    have: dict[tuple[str, str], Path] = {}
    for path in raw_dir.glob("pbj_nurse_*_*.csv"):
        m = _PBJ_FILE.fullmatch(path.name)
        if m and m.group(1) in states:
            have[(m.group(1), m.group(2))] = path
    if not have:
        raise FileNotFoundError(
            f"No PBJ files for {', '.join(states)} in {raw_dir}. Run `nhindex download` first."
        )
    quarters = sorted({q for _, q in have})[-n_quarters:]
    if len(quarters) < n_quarters:
        raise FileNotFoundError(
            f"Found {len(quarters)} quarters of PBJ files, need {n_quarters}. Run `nhindex download`."
        )
    missing = [f"{s} {q}" for s in states for q in quarters if (s, q) not in have]
    if missing:
        raise FileNotFoundError(
            f"Missing PBJ files: {', '.join(missing)}. Run `nhindex download`."
        )
    return [have[(s, q)] for s in states for q in quarters]


# USDA Economic Research Service, Rural-Urban Continuum Codes 2023:
# https://www.ers.usda.gov/data-products/rural-urban-continuum-codes
# Codes 1-3 are metro counties (urban), 4-9 nonmetro (rural).
RUCC_FILE = "2023-rural-urban-continuum-codes.csv"
RURAL_MIN_CODE = 4


def load_rucc(con, csv_path: Path) -> None:
    """county_rucc: one row per US county with its 2023 code and rural flag.

    USDA publishes the file in long form (one row per county and attribute) and
    in Latin-1, not UTF-8 (for example "Doña Ana County").
    """
    con.execute(f"""
        CREATE OR REPLACE TABLE county_rucc AS
        SELECT FIPS AS county_fips5,
               any_value(State) AS state,
               any_value(County_Name) AS county_name,
               max(CASE WHEN Attribute = 'RUCC_2023' THEN TRY_CAST(Value AS INTEGER) END)
                   AS rucc_2023,
               max(CASE WHEN Attribute = 'Description' THEN Value END) AS rucc_description,
               max(CASE WHEN Attribute = 'Population_2020' THEN TRY_CAST(Value AS INTEGER) END)
                   AS population_2020
        FROM read_csv('{Path(csv_path).as_posix()}', header = true, all_varchar = true,
                      encoding = 'latin-1')
        GROUP BY FIPS
    """)
    con.execute(f"""
        ALTER TABLE county_rucc ADD COLUMN rural BOOLEAN;
        UPDATE county_rucc SET rural = rucc_2023 >= {RURAL_MIN_CODE};
    """)


def build_database(
    db_path: Path, raw_dir: Path, states: tuple[str, ...], n_quarters: int = 8,
    external_dir: Path | None = None,
) -> duckdb.DuckDBPyConnection:
    pbj_files = select_pbj_files(raw_dir, states, n_quarters)
    con = connect(db_path)
    load_raw_pbj(con, pbj_files, states)
    load_provider_info(con, raw_dir / "provider_info_national.csv", states)
    build_pbj_daily(con)
    rucc = (external_dir or raw_dir.parent / "external") / "usda" / RUCC_FILE
    if not rucc.exists():
        raise FileNotFoundError(
            f"Missing {rucc}. Download it from "
            "https://www.ers.usda.gov/data-products/rural-urban-continuum-codes")
    load_rucc(con, rucc)
    return con
