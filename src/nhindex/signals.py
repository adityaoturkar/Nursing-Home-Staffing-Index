"""The four staffing signals, per county, state and quarter.

Rules (decided 2026-12-26; also listed on the site's Method page):

- Every signal uses hands-on hours (`nurse_hands_on_hours`).
- A day is *counted* if it has residents and nurse hours. Days with residents
  but zero nurse hours are *unreported* and left out.
- A nursing-home quarter missing more than 10% of its calendar days is left out
  of all four signals, and the number left out is reported.
- Ratios add up hours and resident days first, then divide.
- Bad day: a counted day below 80% of the nursing home's average over all its
  counted days in the quarter. A side check uses separate weekday and weekend
  averages.
- HPRD trend: change in hands-on HPRD from the same quarter a year earlier, over
  nursing homes included in both quarters.

`Variant` switches on the sensitivity checks the user asked for: dropping
likely partly reported days, and leaving small nursing homes out of bad days.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .settings import sql_list

MISSING_LIMIT = 0.10     # nursing-home quarter left out above this share of missing days
BAD_DAY_RATIO = 0.80     # bad day: below 80% of the nursing home's own average
PARTIAL_DAY_RATIO = 0.50  # likely partly reported: below 50% of the NH's average
MIN_HOMES_SHOWN = 3      # county signals hidden below this many nursing homes
INCOMPLETE_QUARTERS = ("2025Q4",)  # about 90 CA nursing homes missing from the CMS file


@dataclass(frozen=True)
class Variant:
    name: str
    drop_partial_days: bool = False   # leave out days under 50% of the NH's average
    bad_days_split: bool = False      # bad days judged against weekday / weekend averages
    min_residents_bad_days: float = 0  # leave smaller nursing homes out of bad days only


VARIANTS = [
    Variant("main"),
    Variant("without_partial_days", drop_partial_days=True),
    Variant("bad_days_split", bad_days_split=True),
    Variant("bad_days_20plus_residents", min_residents_bad_days=20),
]


def _quarter_list(quarters) -> str:
    for q in quarters:
        if not re.fullmatch(r"\d{4}Q[1-4]", q):
            raise ValueError(f"Bad quarter label: {q!r}")
    return ", ".join(f"'{q}'" for q in quarters)


def _days_sql(states: tuple[str, ...]) -> str:
    """Every nursing-home day, tagged: counted, unreported, likely partly reported."""
    return f"""
        WITH d AS (
            SELECT provnum, state, county_fips5, county_name, quarter, work_date,
                   dayofweek(work_date) IN (0, 6) AS weekend,
                   census,
                   nurse_hands_on_hours AS h,
                   nurse_hands_on_hours_ctr AS h_ctr,
                   nurse_with_admin_hours AS h_all,
                   coalesce(flag_no_nurse_hours, false) AS unreported,
                   census > 0 AND NOT coalesce(flag_no_nurse_hours, false)
                       AND nurse_hands_on_hours IS NOT NULL AS counted,
                   date_diff('day', date_trunc('quarter', work_date),
                             date_trunc('quarter', work_date) + INTERVAL 3 MONTH) AS q_days
            FROM pbj_daily
            WHERE state IN ({sql_list(states)}) AND work_date IS NOT NULL
        ),
        avg0 AS (
            SELECT provnum, quarter,
                   sum(h) FILTER (WHERE counted) / sum(census) FILTER (WHERE counted) AS avg_hprd
            FROM d GROUP BY ALL
        )
        SELECT d.*,
               CASE WHEN d.counted THEN d.h / d.census END AS hprd,
               coalesce(d.counted AND d.h / d.census < {PARTIAL_DAY_RATIO} * a.avg_hprd, false)
                   AS partial,
               coalesce(d.counted AND (
                   (lag(d.unreported) OVER w AND lag(d.work_date) OVER w = d.work_date - 1)
                   OR (lead(d.unreported) OVER w AND lead(d.work_date) OVER w = d.work_date + 1)
               ), false) AS next_to_unreported
        FROM d JOIN avg0 a USING (provnum, quarter)
        WINDOW w AS (PARTITION BY d.provnum ORDER BY d.work_date)
    """


def build_tagged_days(con, states: tuple[str, ...]) -> None:
    con.execute(f"CREATE OR REPLACE TABLE signal_days AS {_days_sql(states)}")


def _home_quarters_sql(v: Variant) -> str:
    """One row per nursing-home quarter: whether it is included, and its sums."""
    use = "counted AND NOT partial" if v.drop_partial_days else "counted"
    return f"""
        WITH u AS (SELECT *, {use} AS used FROM signal_days),
        hq AS (
            SELECT provnum, quarter, any_value(state) AS state,
                   any_value(county_fips5) AS county_fips5, any_value(county_name) AS county_name,
                   any_value(q_days) AS q_days,
                   count(*) AS row_days,
                   count(*) FILTER (WHERE counted) AS counted_days,
                   count(*) FILTER (WHERE unreported) AS unreported_days,
                   count(*) FILTER (WHERE NOT unreported AND coalesce(census, 0) = 0)
                       AS zero_resident_days,
                   1 - count(*) FILTER (WHERE counted) / any_value(q_days) AS missing_share,
                   sum(census) FILTER (WHERE counted) / count(*) FILTER (WHERE counted)
                       AS avg_residents,
                   sum(h) FILTER (WHERE used) AS h, sum(census) FILTER (WHERE used) AS c,
                   sum(h_ctr) FILTER (WHERE used) AS h_ctr,
                   sum(h) FILTER (WHERE used AND NOT weekend) AS h_wd,
                   sum(census) FILTER (WHERE used AND NOT weekend) AS c_wd,
                   sum(h) FILTER (WHERE used AND weekend) AS h_we,
                   sum(census) FILTER (WHERE used AND weekend) AS c_we,
                   sum(h_all) FILTER (WHERE used AND NOT weekend) AS h_all_wd,
                   sum(h_all) FILTER (WHERE used AND weekend) AS h_all_we
            FROM u GROUP BY provnum, quarter
        )
        SELECT *, coalesce(missing_share <= {MISSING_LIMIT}, false) AS included,
               CASE WHEN coalesce(missing_share <= {MISSING_LIMIT}, false) THEN NULL
                    WHEN unreported_days >= zero_resident_days
                         AND unreported_days >= q_days - row_days THEN 'unreported days'
                    WHEN zero_resident_days >= q_days - row_days THEN 'days with no residents'
                    ELSE 'days missing from the CMS file' END AS left_out_reason
        FROM hq
    """


def _bad_days_sql(v: Variant) -> str:
    """Per nursing-home quarter: counted days used for bad days, and how many were bad."""
    use = "counted AND NOT partial" if v.drop_partial_days else "counted"
    if v.bad_days_split:
        normal = "CASE WHEN u.weekend THEN hq.h_we / hq.c_we ELSE hq.h_wd / hq.c_wd END"
    else:
        normal = "hq.h / hq.c"
    small = (f" AND hq.avg_residents >= {v.min_residents_bad_days}"
             if v.min_residents_bad_days else "")
    return f"""
        SELECT u.provnum, u.quarter,
               count(*) AS bd_days,
               count(*) FILTER (WHERE u.hprd < {BAD_DAY_RATIO} * ({normal})) AS bad_days
        FROM (SELECT * FROM signal_days WHERE {use}) u
        JOIN home_q hq USING (provnum, quarter)
        WHERE hq.included{small}
        GROUP BY ALL
    """


def _geo_sql(level: str) -> str:
    if level == "county":
        return "state, county_fips5 AS geo_id, any_value(county_name) AS geo_name"
    if level == "rural_urban":
        return ("state, CASE WHEN rural THEN 'rural' ELSE 'urban' END AS geo_id, "
                "CASE WHEN rural THEN 'Rural counties' ELSE 'Urban counties' END AS geo_name")
    return "state, state AS geo_id, state AS geo_name"


_GROUP_BY = {"county": "state, county_fips5", "rural_urban": "state, rural", "state": "state"}


def _table_exists(con, name: str) -> bool:
    """Whether `name` exists in the database being written to. information_schema lists
    tables in every attached database too (such as the saved one that `nhindex signals
    --no-save` attaches read-only), so the search is limited to the current one."""
    return con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ? "
        "AND table_catalog = current_database() AND table_schema = current_schema()", [name]
    ).fetchone()[0] > 0


def build_signals(con, states: tuple[str, ...], variants=VARIANTS) -> None:
    """Create `home_quarter_signals` and `signals` (county and state rows, every variant)."""
    build_tagged_days(con, states)
    con.execute("DROP TABLE IF EXISTS signals")
    con.execute("DROP TABLE IF EXISTS home_quarter_signals")
    for v in variants:
        con.execute(f"CREATE OR REPLACE TEMP TABLE home_q_base AS {_home_quarters_sql(v)}")
        has_rucc = _table_exists(con, "county_rucc")
        con.execute(
            "CREATE OR REPLACE TEMP TABLE home_q AS SELECT hq.*, "
            + ("r.rural FROM home_q_base hq LEFT JOIN county_rucc r USING (county_fips5)"
               if has_rucc else "NULL::BOOLEAN AS rural FROM home_q_base hq"))
        con.execute(f"CREATE OR REPLACE TEMP TABLE bad AS {_bad_days_sql(v)}")
        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE trend_pairs AS
            SELECT cur.provnum, cur.quarter, cur.h AS h_now, cur.c AS c_now,
                   prev.h AS h_prev, prev.c AS c_prev
            FROM home_q cur JOIN home_q prev
              ON prev.provnum = cur.provnum
             AND prev.quarter = (CAST(substr(cur.quarter, 1, 4) AS INT) - 1)::VARCHAR
                                || substr(cur.quarter, 5)
            WHERE cur.included AND prev.included
        """)
        table_exists = _table_exists(con, "signals")
        verb = "INSERT INTO signals" if table_exists else "CREATE TABLE signals AS"
        parts = []
        levels = ("county", "rural_urban", "state") if has_rucc else ("county", "state")
        for level in levels:
            parts.append(f"""
                SELECT '{v.name}' AS variant, '{level}' AS level, {_geo_sql(level)}, hq.quarter,
                       hq.quarter IN ({_quarter_list(INCOMPLETE_QUARTERS)}) AS incomplete_quarter,
                       count(DISTINCT hq.county_fips5) AS counties,
                       count(*) AS nursing_homes_reporting,
                       count(*) FILTER (WHERE NOT hq.included) AS nursing_homes_left_out,
                       count(*) FILTER (WHERE hq.included) AS nursing_homes,
                       sum(hq.h) FILTER (WHERE hq.included)
                           / sum(hq.c) FILTER (WHERE hq.included) AS hands_on_hprd,
                       sum(hq.h_wd) FILTER (WHERE hq.included)
                           / sum(hq.c_wd) FILTER (WHERE hq.included) AS weekday_hprd,
                       sum(hq.h_we) FILTER (WHERE hq.included)
                           / sum(hq.c_we) FILTER (WHERE hq.included) AS weekend_hprd,
                       1 - (sum(hq.h_we) FILTER (WHERE hq.included)
                            / sum(hq.c_we) FILTER (WHERE hq.included))
                         / (sum(hq.h_wd) FILTER (WHERE hq.included)
                            / sum(hq.c_wd) FILTER (WHERE hq.included)) AS weekend_drop,
                       sum(hq.h_ctr) FILTER (WHERE hq.included)
                           / sum(hq.h) FILTER (WHERE hq.included) AS agency_share,
                       sum(hq.h_all_wd) FILTER (WHERE hq.included)
                           / sum(hq.c_wd) FILTER (WHERE hq.included) AS weekday_hprd_all_staff,
                       sum(hq.h_all_we) FILTER (WHERE hq.included)
                           / sum(hq.c_we) FILTER (WHERE hq.included) AS weekend_hprd_all_staff,
                       1 - (sum(hq.h_all_we) FILTER (WHERE hq.included)
                            / sum(hq.c_we) FILTER (WHERE hq.included))
                         / (sum(hq.h_all_wd) FILTER (WHERE hq.included)
                            / sum(hq.c_wd) FILTER (WHERE hq.included)) AS weekend_drop_all_staff,
                       count(b.provnum) AS bad_day_nursing_homes,
                       sum(b.bad_days) / sum(b.bd_days) AS bad_day_share,
                       count(t.provnum) AS hprd_trend_nursing_homes,
                       (sum(t.h_now) / sum(t.c_now)) / (sum(t.h_prev) / sum(t.c_prev)) - 1
                           AS hprd_trend
                FROM home_q hq
                LEFT JOIN bad b USING (provnum, quarter)
                LEFT JOIN trend_pairs t USING (provnum, quarter)
                {"WHERE hq.rural IS NOT NULL" if level == "rural_urban" else ""}
                GROUP BY {_GROUP_BY[level]}, hq.quarter
            """)
        con.execute(f"{verb} {' UNION ALL '.join(parts)}")
        hq_exists = _table_exists(con, "home_quarter_signals")
        verb = "INSERT INTO home_quarter_signals" if hq_exists else "CREATE TABLE home_quarter_signals AS"
        con.execute(f"""{verb}
            SELECT '{v.name}' AS variant, hq.*, b.bd_days, b.bad_days
            FROM home_q hq LEFT JOIN bad b USING (provnum, quarter)
        """)
    con.execute(f"""
        CREATE OR REPLACE TABLE signals AS
        SELECT *, level <> 'county' OR nursing_homes >= {MIN_HOMES_SHOWN} AS shown FROM signals
    """)
