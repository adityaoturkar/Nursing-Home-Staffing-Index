"""Check our numbers against LTCCC's published nurse staffing file.

LTCCC (Long Term Care Community Coalition, nursinghome411.org) publishes a
facility-level spreadsheet each quarter, built from the same CMS PBJ data.
If our download, filters and sums are right, every nursing home should match.

All rates are "hours divided by resident days" (a weighted ratio), never an
average of per-nursing-home averages.
"""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path

from .settings import sql_list

LTCCC_NURSE_SHEET = "Nurse"

# LTCCC column -> our name. Hours and census are LTCCC's daily averages for
# the quarter (quarter total / calendar days).
LTCCC_COLUMNS = {
    "PROVNUM": "provnum",
    "State": "state",
    "PROVNAME": "provname",
    "MDScensus": "census",
    "Total Nurse Staff Hours": "total_hours",
    "Total Nurse Care Staff Hours (excl. Admin/DON)": "care_hours",
    "Total RN Hours (w/ Admin, DON)": "rn_with_admin_hours",
    "Total Contract Hours": "contract_hours",
    "Total Nurse Staff HPRD": "total_hprd",
    "Total RN Staff HPRD": "rn_hprd",
    "Total Nurse Care Staff HPRD (excl. Admin/DON)": "care_hprd",
    "% Total Nurse Contract": "contract_share",
}

# Measures compared nursing home by nursing home: (our name, label, decimals to show).
FACILITY_MEASURES = [
    ("census", "Average residents per day", 2),
    ("total_hours", "Total nurse hours per day", 2),
    ("total_hprd", "Total nurse hours per resident day", 3),
    ("rn_hprd", "RN hours per resident day", 3),
    ("care_hprd", "Hands-on nurse hours per resident day", 3),
    ("contract_share", "Contract (agency) share of nurse hours", 4),
]

EXACT = 1e-9  # differences smaller than this are floating-point noise


def read_ltccc_nurse(path: Path, states: tuple[str, ...]) -> list[dict]:
    """Rows of LTCCC's Nurse sheet for the given states.

    PROVNUM is kept as text. If Excel ever stored one as a number, it is
    padded back to 6 characters, and counted so the report can say so.

    "% Total Nurse Contract" is a share of hours, so it can never be above 1.
    LTCCC's Q2 2026 file stores it as a fraction (0.0387), but its Q2 2025 file
    as a percentage (3.87). If any value is above 1, the whole column is read
    as a percentage and divided by 100, and `contract_share_was_percent` is set
    so the report can say so. Our own numbers are never changed.
    """
    import openpyxl  # only needed for this check

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = wb[LTCCC_NURSE_SHEET].iter_rows(values_only=True)
    header = list(next(rows))
    idx = {}
    for src in LTCCC_COLUMNS:
        if src not in header:
            raise ValueError(f"LTCCC file has no column {src!r}")
        idx[src] = header.index(src)
    out = []
    for r in rows:
        if r[idx["State"]] not in states:
            continue
        rec = {dst: r[idx[src]] for src, dst in LTCCC_COLUMNS.items()}
        pid = rec["provnum"]
        rec["provnum_was_number"] = not isinstance(pid, str)
        rec["provnum"] = pid if isinstance(pid, str) else str(int(pid)).zfill(6)
        out.append(rec)
    wb.close()
    as_percent = any((r["contract_share"] or 0) > 1 for r in out)
    for r in out:
        r["contract_share_was_percent"] = as_percent
        if as_percent and r["contract_share"] is not None:
            r["contract_share"] = r["contract_share"] / 100
    return out


def load_ltccc(con, rows: list[dict], quarter: str) -> None:
    con.execute("""
        CREATE OR REPLACE TABLE ltccc_nurse (
            quarter VARCHAR, provnum VARCHAR, state VARCHAR, provname VARCHAR,
            census DOUBLE, total_hours DOUBLE, care_hours DOUBLE, rn_with_admin_hours DOUBLE,
            contract_hours DOUBLE, total_hprd DOUBLE, rn_hprd DOUBLE, care_hprd DOUBLE,
            contract_share DOUBLE, provnum_was_number BOOLEAN,
            contract_share_was_percent BOOLEAN)
    """)
    cols = ["provnum", "state", "provname", "census", "total_hours", "care_hours", "rn_with_admin_hours",
            "contract_hours", "total_hprd", "rn_hprd", "care_hprd", "contract_share",
            "provnum_was_number", "contract_share_was_percent"]
    con.executemany(
        f"INSERT INTO ltccc_nurse VALUES (?, {', '.join('?' * len(cols))})",
        [[quarter] + [r[c] for c in cols] for r in rows],
    )


def _ours_by_home_sql(quarter: str, states: tuple[str, ...]) -> str:
    """Our per-nursing-home figures, built the way LTCCC builds theirs."""
    return f"""
        SELECT provnum, state, any_value(provname) AS provname,
               count(*) AS days_reported,
               sum(census) AS resident_days,
               sum(nurse_with_admin_hours) AS total_hours_q,
               sum(census) / any_value(q_days) AS census,
               sum(nurse_with_admin_hours) / any_value(q_days) AS total_hours,
               sum(nurse_with_admin_hours) / nullif(sum(census), 0) AS total_hprd,
               sum(rn_with_admin_hours) / nullif(sum(census), 0) AS rn_hprd,
               sum(nurse_hands_on_hours) / nullif(sum(census), 0) AS care_hprd,
               sum(nurse_with_admin_hours_ctr) / nullif(sum(nurse_with_admin_hours), 0) AS contract_share,
               count(*) FILTER (WHERE flag_any) AS flagged_days
        FROM (
            SELECT *,
                   date_diff('day', date_trunc('quarter', work_date),
                             date_trunc('quarter', work_date) + INTERVAL 3 MONTH) AS q_days
            FROM pbj_daily
            WHERE quarter = '{quarter}' AND state IN ({sql_list(states)})
        )
        GROUP BY provnum, state
    """


def match_summary(con, quarter: str, states: tuple[str, ...]) -> dict:
    """How many nursing homes are in each source and how many match on facility ID."""
    return dict(zip(
        ["ours", "ltccc", "matched", "only_ours", "only_ltccc", "ltccc_ids_stored_as_numbers",
         "ids_with_letters"],
        con.execute(f"""
            WITH o AS ({_ours_by_home_sql(quarter, states)}),
                 l AS (SELECT * FROM ltccc_nurse WHERE quarter = '{quarter}')
            SELECT (SELECT count(*) FROM o), (SELECT count(*) FROM l),
                   (SELECT count(*) FROM o JOIN l USING (provnum)),
                   (SELECT count(*) FROM o WHERE provnum NOT IN (SELECT provnum FROM l)),
                   (SELECT count(*) FROM l WHERE provnum NOT IN (SELECT provnum FROM o)),
                   (SELECT count(*) FROM l WHERE provnum_was_number),
                   (SELECT count(*) FROM o WHERE regexp_matches(provnum, '[A-Za-z]'))
        """).fetchone(),
    ))


def facility_comparison(con, quarter: str, states: tuple[str, ...]) -> list[dict]:
    """One row per matched nursing home: ours, LTCCC's and the difference per measure,
    sorted by the largest absolute difference in total nurse HPRD."""
    sel = ",\n".join(
        f"o.{m} AS ours_{m}, l.{m} AS ltccc_{m}, o.{m} - l.{m} AS diff_{m}"
        for m, _, _ in FACILITY_MEASURES
    )
    cur = con.execute(f"""
        WITH o AS ({_ours_by_home_sql(quarter, states)}),
             l AS (SELECT * FROM ltccc_nurse WHERE quarter = '{quarter}')
        SELECT o.provnum, o.state, o.provname, o.flagged_days, {sel}
        FROM o JOIN l USING (provnum)
        ORDER BY abs(coalesce(o.total_hprd, 0) - coalesce(l.total_hprd, 0)) DESC,
                 abs(coalesce(o.census, 0) - coalesce(l.census, 0)) DESC, o.provnum
    """)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def difference_stats(rows: list[dict]) -> list[dict]:
    """Per measure: largest difference, and how many nursing homes differ at all."""
    out = []
    for m, label, _ in FACILITY_MEASURES:
        diffs = [abs(r[f"diff_{m}"]) for r in rows if r[f"diff_{m}"] is not None]
        nulls = sum(1 for r in rows if r[f"diff_{m}"] is None)
        out.append({
            "measure": label,
            "homes_compared": len(diffs),
            "homes_different": sum(1 for d in diffs if d > EXACT),
            "largest_difference": max(diffs, default=0.0),
            "missing_in_one_source": nulls,
        })
    return out


def state_measures(con, quarter: str, state: str) -> dict:
    """Our state-level figures for one quarter, as weighted ratios."""
    cols = ["nursing_homes", "avg_residents", "total_hprd", "rn_hprd", "care_hprd",
            "weekday_hprd", "weekend_hprd", "weekend_drop", "agency_share",
            "resident_days", "total_hours"]
    row = con.execute(f"""
        WITH d AS (
            SELECT *, dayofweek(work_date) IN (0, 6) AS weekend
            FROM pbj_daily WHERE quarter = '{quarter}' AND state IN ({sql_list((state,))})
        ),
        r AS (
            SELECT count(DISTINCT provnum) AS nursing_homes,
                   sum(census) / count(DISTINCT work_date) AS avg_res,
                   sum(nurse_with_admin_hours) / sum(census) AS tot,
                   sum(rn_with_admin_hours) / sum(census) AS rn,
                   sum(nurse_hands_on_hours) / sum(census) AS care,
                   sum(nurse_with_admin_hours) FILTER (WHERE NOT weekend)
                       / sum(census) FILTER (WHERE NOT weekend) AS wkday,
                   sum(nurse_with_admin_hours) FILTER (WHERE weekend)
                       / sum(census) FILTER (WHERE weekend) AS wkend,
                   sum(nurse_with_admin_hours_ctr) / sum(nurse_with_admin_hours) AS agency,
                   sum(census) AS res_days, sum(nurse_with_admin_hours) AS hrs
            FROM d
        )
        SELECT nursing_homes, avg_res, tot, rn, care, wkday, wkend, 1 - wkend / wkday, agency,
               res_days, hrs
        FROM r
    """).fetchone()
    return dict(zip(cols, row))


def ltccc_state_measures(con, quarter: str, state: str) -> dict:
    """LTCCC's state figures, rebuilt from their facility rows the way their
    own Summary sheet does it (sum of hours / sum of census)."""
    cols = ["nursing_homes", "avg_residents", "total_hprd", "rn_hprd", "care_hprd", "agency_share"]
    row = con.execute(f"""
        SELECT count(*), sum(census), sum(total_hours) / sum(census),
               sum(rn_with_admin_hours) / sum(census), sum(care_hours) / sum(census),
               sum(contract_hours) / sum(total_hours)
        FROM ltccc_nurse WHERE quarter = '{quarter}' AND state IN ({sql_list((state,))})
    """).fetchone()
    return dict(zip(cols, row))


def load_targets(path: Path) -> dict:
    """Targets file: [[target]] tables with measure, value, source, note."""
    return tomllib.loads(Path(path).read_text())


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
