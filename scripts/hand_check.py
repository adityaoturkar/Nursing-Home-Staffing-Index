"""Write a separate spreadsheet for checking weekday and weekend hands-on hours.

One sheet per nursing home with its daily rows, and a Summary sheet that shows the
pipeline's figures next to Excel formulas that recompute them from those rows.

    uv run python scripts/hand_check.py --quarter 2025Q2 555929 05A027 056055 555642 555516

Rules (decided 2026-12-26): hands-on hours only; days with residents but zero
nurse hours are treated as unreported and left out; a NH-quarter missing more
than 10% of its days is flagged. Weekend = Saturday and Sunday.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
MISSING_LIMIT = 0.10

DAILY = [
    # (header, SQL expression, number format)
    ("Date", "work_date", "yyyy-mm-dd"),
    ("Day", "strftime(work_date, '%a')", None),
    ("Weekend", "CASE WHEN dayofweek(work_date) IN (0, 6) THEN 'Yes' ELSE 'No' END", None),
    ("Residents (MDScensus)", "census", "0"),
    ("Hrs_RN", "hrs_rn", "0.00"),
    ("Hrs_LPN", "hrs_lpn", "0.00"),
    ("Hrs_CNA", "hrs_cna", "0.00"),
    ("Hrs_NAtrn", "hrs_natrn", "0.00"),
    ("Hrs_MedAide", "hrs_medaide", "0.00"),
    ("Hands-on hours (pipeline)", "nurse_hands_on_hours", "0.00"),
    ("Hands-on hours (Excel: E..I added)", None, "0.00"),
    ("Hrs_RNDON (not counted)", "hrs_rndon", "0.00"),
    ("Hrs_RNadmin (not counted)", "hrs_rnadmin", "0.00"),
    ("Hrs_LPNadmin (not counted)", "hrs_lpnadmin", "0.00"),
    ("Unreported day", "CASE WHEN flag_no_nurse_hours THEN 'Yes' ELSE 'No' END", None),
    ("Counted", "CASE WHEN flag_no_nurse_hours OR flag_census_zero THEN 'No' ELSE 'Yes' END", None),
    ("Flags", "array_to_string(flag_reasons, ', ')", None),
]
COL = {h: get_column_letter(i + 1) for i, (h, _, _) in enumerate(DAILY)}
BOLD = Font(bold=True)
HEAD = PatternFill("solid", fgColor="FFD84A")


def pipeline_summary(con, quarter: str, provnum: str) -> dict:
    row = con.execute("""
        WITH d AS (
            SELECT *, dayofweek(work_date) IN (0, 6) AS weekend,
                   NOT (flag_no_nurse_hours OR flag_census_zero) AS counted
            FROM pbj_daily WHERE quarter = ? AND provnum = ?
        )
        SELECT any_value(provname), any_value(county_name), count(*),
               count(*) FILTER (WHERE NOT counted),
               sum(nurse_hands_on_hours) FILTER (WHERE counted AND NOT weekend),
               sum(census) FILTER (WHERE counted AND NOT weekend),
               sum(nurse_hands_on_hours) FILTER (WHERE counted AND weekend),
               sum(census) FILTER (WHERE counted AND weekend)
        FROM d
    """, [quarter, provnum]).fetchone()
    keys = ["name", "county", "days", "unreported", "wd_hours", "wd_res", "we_hours", "we_res"]
    s = dict(zip(keys, row))
    s["wd_hprd"] = s["wd_hours"] / s["wd_res"] if s["wd_res"] else None
    s["we_hprd"] = s["we_hours"] / s["we_res"] if s["we_res"] else None
    s["drop"] = 1 - s["we_hprd"] / s["wd_hprd"] if s["wd_hprd"] and s["we_hprd"] is not None else None
    return s


def home_sheet(wb, con, quarter: str, provnum: str) -> int:
    ws = wb.create_sheet(provnum)
    exprs = ", ".join(e if e else "NULL" for _, e, _ in DAILY)
    rows = con.execute(f"SELECT {exprs} FROM pbj_daily WHERE quarter = ? AND provnum = ? "
                       "ORDER BY work_date", [quarter, provnum]).fetchall()
    ws.append([h for h, _, _ in DAILY])
    for c in ws[1]:
        c.font, c.fill = BOLD, HEAD
    excel_col = list(COL).index("Hands-on hours (Excel: E..I added)")
    for r, values in enumerate(rows, start=2):
        values = list(values)
        values[excel_col] = f"=SUM({COL['Hrs_RN']}{r}:{COL['Hrs_MedAide']}{r})"
        ws.append(values)
        for i, (_, _, fmt) in enumerate(DAILY):
            if fmt:
                ws.cell(r, i + 1).number_format = fmt
    for i, (h, _, _) in enumerate(DAILY):
        ws.column_dimensions[get_column_letter(i + 1)].width = max(10, min(len(h) + 2, 30))
    ws.freeze_panes = "B2"
    return len(rows) + 1


def summary_sheet(ws, con, quarter: str, homes: list[str], last_rows: dict) -> None:
    headers = ["ID", "Name", "County", "Days", "Unreported days", "Share missing",
               f"Missing > {MISSING_LIMIT:.0%}?",
               "Weekday hands-on HPRD (pipeline)", "Weekday HPRD (Excel)",
               "Weekend hands-on HPRD (pipeline)", "Weekend HPRD (Excel)",
               "Weekend drop (pipeline)", "Weekend drop (Excel)"]
    ws.append([f"Hand check, California {quarter}: hands-on hours per resident day"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Unreported days (residents but zero nurse hours) are left out. "
               "Weekend = Saturday and Sunday. The Excel columns recompute each "
               "figure from the nursing home's own sheet, so they should equal the pipeline columns."])
    ws.append([])
    ws.append(headers)
    for c in ws[4]:
        c.font, c.fill = BOLD, HEAD
    H, W, CNT, RES = (COL["Hands-on hours (Excel: E..I added)"], COL["Weekend"],
                      COL["Counted"], COL["Residents (MDScensus)"])
    for n, p in enumerate(homes, start=5):
        s = pipeline_summary(con, quarter, p)
        last = last_rows[p]
        sh = f"'{p}'!"

        def ratio(weekend: str) -> str:
            rng = lambda col: f"{sh}${col}$2:${col}${last}"  # noqa: E731
            num = f'SUMIFS({rng(H)},{rng(W)},"{weekend}",{rng(CNT)},"Yes")'
            den = f'SUMIFS({rng(RES)},{rng(W)},"{weekend}",{rng(CNT)},"Yes")'
            return f'IFERROR({num}/{den},"")'

        ws.append([p, s["name"], s["county"], s["days"], s["unreported"],
                   s["unreported"] / s["days"],
                   "Yes" if s["unreported"] / s["days"] > MISSING_LIMIT else "No",
                   s["wd_hprd"], "=" + ratio("No"), s["we_hprd"], "=" + ratio("Yes"),
                   s["drop"], f'=IFERROR(1-K{n}/I{n},"")'])
        for col, fmt in (("F", "0.0%"), ("H", "0.0000"), ("I", "0.0000"), ("J", "0.0000"),
                         ("K", "0.0000"), ("L", "0.0%"), ("M", "0.0%")):
            ws[f"{col}{n}"].number_format = fmt
    for i, w in enumerate([9, 44, 14, 6, 10, 9, 10, 14, 12, 14, 12, 12, 12], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quarter", required=True)
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "nhindex.duckdb")
    ap.add_argument("--out", type=Path)
    ap.add_argument("homes", nargs="+", help="facility IDs (PROVNUM)")
    args = ap.parse_args()

    con = duckdb.connect(str(args.db), read_only=True)
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"
    last_rows = {p: home_sheet(wb, con, args.quarter, p) for p in args.homes}
    summary_sheet(summary, con, args.quarter, args.homes, last_rows)
    out = args.out or ROOT / "data" / "validation" / f"hand-check-CA-{args.quarter}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
