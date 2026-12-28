"""Data checks to review before any signal is calculated.

Every check is broken down by state, so the same report works for one state
or for all of them.
"""

from __future__ import annotations

from .db import FLAG_RULES, NURSE_HOUR_GROUPS


def _rows(con, sql: str) -> list[dict]:
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def states_loaded(con) -> list[str]:
    return [r[0] for r in con.execute("SELECT DISTINCT state FROM pbj_daily ORDER BY 1").fetchall()]


def quarter_summary(con) -> list[dict]:
    """Per state and quarter: nursing homes, rows, first/last date, missing and duplicate days.

    "Missing days" counts, for every nursing home that reported at least once in the
    quarter, the calendar days of that quarter with no row for it.
    "Duplicate rows" counts extra rows for the same nursing home and date.
    """
    return _rows(con, """
        WITH bounds AS (
            SELECT DISTINCT quarter,
                   make_date(CAST(left(quarter, 4) AS INT),
                             3 * (CAST(right(quarter, 1) AS INT) - 1) + 1, 1) AS q_start
            FROM pbj_daily
        ),
        b AS (
            SELECT quarter, q_start,
                   CAST(q_start + INTERVAL 3 MONTH - INTERVAL 1 DAY AS DATE) AS q_end
            FROM bounds
        ),
        home_q AS (
            SELECT d.state, d.quarter, d.provnum,
                   count(*)                                      AS n_rows,
                   count(DISTINCT d.work_date)                   AS n_days,
                   count(*) FILTER (WHERE d.work_date NOT BETWEEN b.q_start AND b.q_end)
                                                                 AS n_outside,
                   date_diff('day', b.q_start, b.q_end) + 1      AS expected_days
            FROM pbj_daily d JOIN b USING (quarter)
            GROUP BY ALL
        ),
        dates AS (
            SELECT state, quarter, min(work_date) AS first_date, max(work_date) AS last_date,
                   count(*) FILTER (WHERE quarter <> source_quarter) AS label_mismatch
            FROM pbj_daily GROUP BY state, quarter
        )
        SELECT h.state, h.quarter,
               count(*)                                              AS nursing_homes,
               sum(n_rows)                                           AS rows,
               any_value(first_date)                                 AS first_date,
               any_value(last_date)                                  AS last_date,
               any_value(expected_days)                              AS days_in_quarter,
               count(*) FILTER (WHERE n_days < expected_days)        AS nh_missing_days,
               sum(expected_days - n_days)                           AS missing_nh_days,
               count(*) FILTER (WHERE n_rows > n_days)               AS nh_with_duplicates,
               sum(n_rows - n_days)                                  AS duplicate_rows,
               sum(n_outside)                                        AS rows_outside_quarter,
               any_value(label_mismatch)                             AS rows_wrong_file
        FROM home_q h JOIN dates USING (state, quarter)
        GROUP BY h.state, h.quarter
        ORDER BY h.state, h.quarter
    """)


def missing_day_detail(con, limit: int = 15) -> list[dict]:
    """The nursing homes with the most missing days, to see whether gaps are real."""
    return _rows(con, f"""
        WITH home_q AS (
            SELECT state, quarter, provnum, any_value(provname) AS provname,
                   count(DISTINCT work_date) AS days_reported,
                   min(work_date) AS first_date, max(work_date) AS last_date
            FROM pbj_daily GROUP BY state, quarter, provnum
        )
        SELECT * FROM home_q
        WHERE days_reported < date_diff('day', date_trunc('quarter', first_date),
                                         date_trunc('quarter', first_date) + INTERVAL 3 MONTH)
        ORDER BY days_reported, state, quarter, provnum
        LIMIT {limit}
    """)


def whole_quarter_gaps(con) -> list[dict]:
    """Nursing homes with no rows at all in a quarter, though they reported before and after.

    The per-quarter missing-day count cannot see these: a nursing home that skips a
    whole quarter is simply not in that quarter.
    """
    return _rows(con, """
        WITH hq AS (SELECT DISTINCT state, quarter, provnum FROM pbj_daily),
             quarters AS (SELECT DISTINCT state, quarter FROM hq),
             span AS (SELECT state, provnum, min(quarter) AS first_q, max(quarter) AS last_q
                      FROM hq GROUP BY state, provnum)
        SELECT q.state, q.quarter,
               count(*) FILTER (WHERE q.quarter > s.first_q AND q.quarter < s.last_q
                                  AND hq.provnum IS NULL) AS nh_absent_between_reports
        FROM quarters q JOIN span s USING (state)
        LEFT JOIN hq ON hq.state = q.state AND hq.quarter = q.quarter AND hq.provnum = s.provnum
        GROUP BY q.state, q.quarter ORDER BY q.state, q.quarter
    """)


def flag_summary(con) -> list[dict]:
    cols = ",\n".join(f"count(*) FILTER (WHERE {f}) AS {f.removeprefix('flag_')}" for f in FLAG_RULES)
    return _rows(con, f"""
        SELECT state, quarter, count(*) AS rows,
               count(*) FILTER (WHERE flag_any) AS flagged_rows,
               {cols}
        FROM pbj_daily GROUP BY state, quarter ORDER BY state, quarter
    """)


def identifier_checks(con) -> list[dict]:
    """Per state: ID formats, county codes, and the match to Provider Information."""
    return _rows(con, """
        WITH latest AS (SELECT max(quarter) AS q FROM pbj_daily),
        pbj AS (
            SELECT state,
                   count(*) FILTER (WHERE length(provnum) <> 6)             AS provnum_not_6_chars,
                   count(*) FILTER (WHERE provnum LIKE '0%')                AS provnum_leading_zero_rows,
                   count(*) FILTER (WHERE county_fips5 IS NULL
                                       OR length(county_fips5) <> 5)        AS bad_county_code_rows,
                   count(DISTINCT county_fips5)                             AS counties,
                   count(DISTINCT provnum)                                  AS pbj_nh_all_quarters,
                   count(DISTINCT provnum) FILTER (
                       WHERE provnum NOT IN (SELECT provnum FROM provider_info)) AS pbj_nh_not_in_provider_info
            FROM pbj_daily GROUP BY state
        ),
        prov AS (
            SELECT "State" AS state,
                   count(*) AS provider_info_nh,
                   count(*) FILTER (WHERE provnum NOT IN (
                       SELECT provnum FROM pbj_daily WHERE quarter = (SELECT q FROM latest)
                   )) AS provider_nh_not_in_latest_pbj
            FROM provider_info GROUP BY "State"
        )
        SELECT pbj.*, coalesce(prov.provider_info_nh, 0) AS provider_info_nh,
               coalesce(prov.provider_nh_not_in_latest_pbj, 0) AS provider_nh_not_in_latest_pbj
        FROM pbj LEFT JOIN prov USING (state)
        ORDER BY state
    """)


def nurse_hour_shares(con) -> list[dict]:
    """Per state: each nurse category's share of hours, and how much is contract."""
    parts = []
    for group, cols in NURSE_HOUR_GROUPS.items():
        for c in cols:
            parts.append(
                f"SELECT state, '{group}' AS role_group, '{c}' AS column_name, "
                f"sum({c.lower()}) AS hours, sum({c.lower()}_ctr) AS contract_hours "
                f"FROM pbj_daily GROUP BY state"
            )
    return _rows(con, f"""
        WITH s AS ({' UNION ALL '.join(parts)})
        SELECT state, role_group, column_name, CAST(round(hours) AS BIGINT) AS hours,
               round(100 * hours / sum(hours) OVER (PARTITION BY state), 1) AS pct_of_nurse_hours,
               round(100 * contract_hours / nullif(hours, 0), 1) AS pct_contract
        FROM s
        ORDER BY state, CASE role_group WHEN 'rn' THEN 1 WHEN 'lpn' THEN 2 ELSE 3 END
    """)
