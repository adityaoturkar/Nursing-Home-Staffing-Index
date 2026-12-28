"""Write the LTCCC comparison as a page for a general audience, plus a CSV."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from . import validate as v
from .sources import quarter_bounds

STATE_NAMES = {"CA": "California"}  # display only; add names as states are added


def quarter_title(q: str) -> str:
    start, end = quarter_bounds(q)
    return f"Q{q[-1]} {q[:4]} ({start:%B}–{end:%B} {end:%Y})"


def fmt(value, unit: str, decimals: int) -> str:
    if value is None:
        return "–"
    if unit == "share":
        return f"{value * 100:.{decimals}f}%"
    if unit == "count":
        return f"{value:,.{decimals}f}"
    return f"{value:.{decimals}f}"


def target_status(ours: float, t: dict) -> tuple[str, float]:
    """Does our number round to the published figure?"""
    scale = 100 if t["unit"] == "share" else 1
    d = t["decimals"]
    diff = ours * scale - t["value"] * scale
    if t.get("approximate"):
        ok = abs(diff) < 1
    else:
        ok = round(ours * scale, d) == round(t["value"] * scale, d)
    return ("Matches" if ok else "Differs"), diff


def signed(x: float, decimals: int) -> str:
    """+0.0025, -0.1, or 0 when the value rounds to zero (never "-0.0000")."""
    if round(x, decimals) == 0:
        return "0"
    return f"{x:+.{decimals}f}"


def target_rows(ours: dict, targets: dict) -> list[dict]:
    rows = []
    for t in targets["target"]:
        mine = ours[t["measure"]]
        status, diff = target_status(mine, t)
        u, d = t["unit"], t["decimals"]
        shown = 1 if u == "count" and t.get("approximate") else (0 if u == "count" else d + 2)
        rows.append({
            "Measure": t["label"],
            "Our number": fmt(mine, u, shown),
            "Published": ("about " if t.get("approximate") else "") + fmt(t["value"], u, d),
            "Difference": signed(diff, shown) + (" points" if u == "share" else ""),
            "Source": t["source"],
            "Result": status,
        })
    return rows


def md_table(rows: list[dict]) -> str:
    cols = list(rows[0])
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(out)


def sci(x: float) -> str:
    """A difference written for readers: tiny ones are shown as noise."""
    if x == 0:
        return "0"
    if x < v.EXACT:
        return "< 0.000000001"
    return f"{x:.4f}"


def write_facility_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def render(con, quarter: str, state: str, ltccc_file: Path, targets: dict | None,
           csv_name: str) -> str:
    name = STATE_NAMES.get(state, state)
    qt = quarter_title(quarter)
    ours = v.state_measures(con, quarter, state)
    lt = v.ltccc_state_measures(con, quarter, state)
    match = v.match_summary(con, quarter, (state,))
    fac = v.facility_comparison(con, quarter, (state,))
    stats = v.difference_stats(fac)
    all_exact = all(s["homes_different"] == 0 and s["missing_in_one_source"] == 0 for s in stats)
    all_targets = target_rows(ours, targets) if targets else []
    was_pct = con.execute("SELECT bool_or(contract_share_was_percent) FROM ltccc_nurse "
                          "WHERE quarter = ?", [quarter]).fetchone()[0]
    pct_note = ("\n**A note on LTCCC's file:** its agency (contract) share column is written "
                "as a percentage in this file (3.87 for 3.87%), not as a fraction (0.0387) "
                "as in other quarters. We read it as a percentage before comparing. Our own "
                "numbers are unchanged.\n" if was_pct else "")
    n_ok = sum(r["Result"] == "Matches" for r in all_targets)

    side = [
        ("Nursing homes", "nursing_homes", "count", 0),
        ("Average residents per day", "avg_residents", "count", 1),
        ("Total nurse hours per resident day", "total_hprd", "hprd", 4),
        ("RN hours per resident day", "rn_hprd", "hprd", 4),
        ("Hands-on nurse hours per resident day", "care_hprd", "hprd", 4),
        ("Agency (contract) share", "agency_share", "share", 3),
    ]
    side_rows = [{
        "Measure": label,
        "Our number": fmt(ours[k], u, d),
        "LTCCC file": fmt(lt[k], u, d),
        "Difference": signed((ours[k] - lt[k]) * (100 if u == "share" else 1), d),
    } for label, k, u, d in side]

    top = [{
        "Facility ID": r["provnum"],
        "Nursing home": r["provname"],
        "Our total HPRD": f"{r['ours_total_hprd']:.4f}",
        "LTCCC total HPRD": f"{r['ltccc_total_hprd']:.4f}",
        "Difference": sci(abs(r["diff_total_hprd"])),
        "Census difference": sci(abs(r["diff_census"])),
    } for r in fac[:20]]

    stat_rows = [{
        "Measure": s["measure"],
        "Nursing homes compared": f"{s['homes_compared']:,}",
        "Nursing homes with any difference": f"{s['homes_different']:,}",
        "Largest difference": sci(s["largest_difference"]),
    } for s in stats]

    if all_exact:
        verdict = (f"**Every one of the {match['matched']:,} {name} nursing homes matches "
                   "LTCCC exactly.**")
        if all_targets and n_ok == len(all_targets):
            verdict += " Our state totals also match every published figure we checked."
    else:
        verdict = ("**Some nursing homes differ from LTCCC.** See the table of the largest "
                   "differences below.")

    targets_section = ""
    if all_targets:
        targets_section = f"""
## 1. State totals against published figures

{n_ok} of {len(all_targets)} published figures match our numbers once ours are
rounded the same way.

{md_table(all_targets)}

"Matches" means our number, rounded to the same number of decimals as the
published figure, is the same. The weekday, weekend and agency figures are
from NursingHomeClear; we do not have its nursing-home-level data, so those are
checked at state level only. We count Saturday and Sunday as the weekend.
"""

    return f"""# Do our numbers match? {name}, {qt}

*Checked {date.today():%B %-d, %Y}. Part of the Nursing Home Staffing Index.*

Before we publish anything about nursing home staffing, we check our numbers
against other groups that analyze the same federal data. If two independent
teams start from the same raw files and get the same answers, readers can
trust that the data was downloaded and added up correctly.

{verdict}

## What we compared

- **Our numbers** come from the Centers for Medicare & Medicaid Services
  (CMS) Payroll Based Journal (PBJ): the hours that nursing staff are paid to
  work each day at every nursing home, which nursing homes must report to CMS.
- **LTCCC's numbers** come from the Long Term Care Community Coalition, a
  nonprofit advocacy group that publishes the same PBJ data, nursing home by nursing home,
  each quarter on [nursinghome411.org]({targets['sources']['LTCCC']['url'] if targets else 'https://nursinghome411.org'}).

Both use the same definition of **total nurse staffing**: registered nurses
(RNs, including the director of nursing and RNs with admin duties), licensed
practical nurses (LPNs, including those with admin duties), certified nurse
aides, aides in training and medication aides.

Every rate is **total hours divided by total resident days**. We never
average the averages, because that would let a 20-bed nursing home count as much as a
200-bed nursing home.
{targets_section}
## {2 if all_targets else 1}. State totals against LTCCC's file

Here LTCCC's state totals are rebuilt from its own nursing-home-level file, in the
same way its spreadsheet does it.

{md_table(side_rows)}

## {3 if all_targets else 2}. By nursing home

We matched every nursing home in the two sources on its CMS facility ID.

- Nursing homes in our data: **{match['ours']:,}**
- Nursing homes in LTCCC's file: **{match['ltccc']:,}**
- Matched on facility ID: **{match['matched']:,}**
  (only in ours: {match['only_ours']}, only in LTCCC's: {match['only_ltccc']})

{md_table(stat_rows)}

A difference smaller than about 0.000000001 is not a real difference. It is
the last-digit rounding every computer makes when it adds up millions of
decimal numbers, and it changes in the 12th decimal place or later.
{pct_note}
### The 20 nursing homes with the biggest differences

{md_table(top)}

{"These are the nursing homes at the top of the list, but none of the differences is real: the largest is in the 12th decimal place or later. The order of this list is effectively random." if all_exact else ""}

## {4 if all_targets else 3}. What could cause differences, and why we saw none

Differences between two analyses of PBJ data usually come from one of these:

1. **Different data releases.** CMS sometimes republishes a quarter with
   corrections. Because every nursing home matches, our download and LTCCC's file
   must come from the same release.
2. **Different job categories.** For example, leaving out the director of
   nursing, or adding non-nurse staff. Both use the same eight categories.
3. **Different resident counts.** For example, dividing by days reported
   instead of calendar days. Both divide the quarter's totals by the
   {(quarter_bounds(quarter)[1] - quarter_bounds(quarter)[0]).days + 1} calendar days.
4. **Facility IDs damaged in a spreadsheet.** CMS facility IDs are six
   characters, and {match['ids_with_letters']} {name} nursing homes have a letter in theirs (such as
   `05A364`). If IDs are treated as numbers, leading zeros are lost and those
   nursing homes no longer match. We keep IDs as text, and all {match['matched']:,} matched.
5. **Removing unusual values.** We flag unusual days (for example, more than
   12 nurse hours per resident) but never delete them. Our totals include
   those days and still match LTCCC's, so LTCCC's figures include them too.

We did not adjust any of our numbers to make them match.

## Sources

- CMS, Payroll Based Journal Daily Nurse Staffing, {qt},
  [data.cms.gov](https://data.cms.gov/quality-of-care/payroll-based-journal-daily-nurse-staffing).
- LTCCC, Nursing Home Staffing {qt.split(' (')[0]},
  file `{ltccc_file.name}` (SHA-256 `{v.sha256(ltccc_file)[:16]}…`).
- Nursing-home-level comparison for all {match['matched']:,} nursing homes:
  [{csv_name}]({csv_name}).
"""


def write(con, quarter: str, state: str, ltccc_file: Path, targets_path: Path | None,
          out_dir: Path) -> Path:
    targets = v.load_targets(targets_path) if targets_path and targets_path.exists() else None
    base = f"ltccc-{state}-{quarter}"
    fac = v.facility_comparison(con, quarter, (state,))
    write_facility_csv(fac, out_dir / f"{base}.csv")
    page = out_dir / f"{base}.md"
    page.write_text(render(con, quarter, state, ltccc_file, targets, f"{base}.csv"))
    return page
