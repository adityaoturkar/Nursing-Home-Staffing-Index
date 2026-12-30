# Project 1  Nursing Home Staffing Index

**Website:** https://adityaoturkar.github.io/Nursing-Home-Staffing-Index/
**DOI:** [10.5281/zenodo.25776429](https://doi.org/10.5281/zenodo.25776429)

## What I'm building

**Nursing Home Staffing Index**: a national index, starting with California in version 1 (v1).

**The problem:** Nursing homes report their staffing to the federal government every day, but the raw files run to over a million rows a quarter. Existing reports focus mainly on staffing levels. It is harder to see where staffing falls short, and whether that is getting better or worse.

**Who it's for:** Families, journalists, researchers, resident advocates and policymakers who want a clear local picture without having to work with raw data.

**What it measures:** The index uses public payroll data from the Centers for Medicare & Medicaid Services (CMS) to compare counties on four staffing warning signs:
 - **Weekend drop** (lead signal): how far hands-on staffing falls on weekends compared with weekdays
 - **Agency use:** the share of hands-on nursing hours worked by contract (agency) staff
 - **Bad days** (supporting): the share of days when a nursing home (NH) falls more than 20% below its own average level for the quarter
 - **HPRD trend** (supporting): hands-on nursing hours per resident per day (HPRD), compared with the same quarter a year earlier

 Counties are ranked on weekend drop and agency use. Bad days and HPRD trend are shown as values, without county ranks.

**Scope:** The index will cover every state. Version 1 covers California only and ranks its counties by weekend drop and agency use; the other states come next (planned for February 2027). The pipeline is already built for this: the states are a setting in `nhindex.toml`, not fixed in the code.

The index does not rate individual nursing homes or show whether any of them broke a rule. It is free, and its method and code are public.

**TLDR:** A free public index that shows where nursing home staffing in the US falls short most often, county by county, using federal payroll data. Version 1 starts with California.

**Reference:** I check my numbers against the Long Term Care Community Coalition (LTCCC), which publishes the same CMS data for each state.

| | data.cms.gov | LTCCC |
|---|---|---|
| **Who runs it** | Federal government | Nonprofit advocacy group |
| **What I get** | Raw daily rows | Finished averages and rankings |
| **How I use it** | Build my own index from it | Check my results against it |

## Goals

- Publish version 1 (California) soon, as a free public website with its method and code open.
- Be cited by researchers and reporters, and used by policymakers.
- Make every figure checkable: each one shows how many nursing homes (NHs) it covers, and is
  checked against an independent source before it is published.
- Extend the index to every state (planned for February 2027).

## What I've done so far

- Built a Python data pipeline that downloads the last 8 quarters of CMS
  staffing data for California and stored it in a DuckDB database
  (see [docs/pipeline.md](docs/pipeline.md)).
- Checked the data quarter by quarter (see [docs/data_check.md](docs/data_check.md)).
- Checked weekday and weekend hours by hand for 5 NHs in Excel; they match the pipeline
  exactly (see [docs/validation/hand-check-CA-2025Q2.xlsx](docs/validation/hand-check-CA-2025Q2.xlsx)).
- Checked California Q2 2026 against LTCCC's published file: all 1,146 nursing homes
  match exactly, and all 8 published state figures match
  (see [docs/validation/ltccc-CA-2026Q2.md](docs/validation/ltccc-CA-2026Q2.md)).
  Both checks are on the site's validation page, [site/validation.html](site/validation.html).
- Checked California Q2 2025 the same way: all 1,141 nursing homes match exactly
  (see [docs/validation/ltccc-CA-2025Q2.md](docs/validation/ltccc-CA-2025Q2.md)). Both
  ends of the HPRD trend (2025Q2 → 2026Q2) are now checked against LTCCC.
- Wrote a data dictionary that defines every field, quoting CMS's own
  definitions (see [docs/data_dictionary.md](docs/data_dictionary.md)).
- Calculated the four signals for every California county, for rural and urban counties
  and for the state, over 8 quarters, with charts
  (see [docs/analysis/signals-CA.md](docs/analysis/signals-CA.md); rules in the
  [one-page design](docs/superpowers/specs/2026-12-26-signals-design.md)). The report
  includes checks on the results: each top-10 county with one NH removed, all nurse staff
  vs hands-on only, and how much the county rankings change from quarter to quarter.
- Stress-tested the rural vs urban differences: median NH, one NH removed, the 3 and 5 most
  extreme NHs removed, NH size, and chains
  (see [docs/analysis/rural-agency-check-CA.md](docs/analysis/rural-agency-check-CA.md)).
  The rural agency and hands-on HPRD gaps hold up; the rural weekend-drop gap does not.

## Data sources

- **CMS Payroll Based Journal (PBJ) Daily Nurse Staffing**, data.cms.gov:
  hours worked each day by each nursing home, by nurse type, split into
  employee and contract staff. Published quarterly.
- **CMS Provider Information** (Provider Data Catalog, dataset `4pq5-n9py`):
  one row per nursing home with name, address, county, beds, ownership and
  star ratings. Updated monthly.
- **USDA Rural-Urban Continuum Codes 2023** (Economic Research Service):
  marks each county metro (urban, codes 1–3) or nonmetro (rural, codes 4–9).

Every field, from CMS and calculated, is defined in the
[data dictionary](docs/data_dictionary.md).

## How to run

The states to include are set in `nhindex.toml` (currently `["CA"]`).

```bash
uv sync
# Once: save the USDA rural codes CSV from
# https://www.ers.usda.gov/data-products/rural-urban-continuum-codes
# as data/external/usda/2023-rural-urban-continuum-codes.csv
uv run nhindex download   # California rows from CMS -> data/raw/
uv run nhindex load       # -> data/nhindex.duckdb
uv run nhindex report     # -> docs/data_check.md
uv run pytest

# Check a quarter against LTCCC (file from nursinghome411.org/data/staffing/)
uv run nhindex validate --quarter 2026Q2 --ltccc-file data/external/ltccc/PBJ-Nurse-Q2-2026.xlsx
uv run nhindex validate --quarter 2025Q2 --ltccc-file data/external/ltccc/PBJ-Nurse-Q2-2025.xlsx

# Hand check: daily rows for chosen NHs, with Excel formulas -> docs/validation/
uv run python scripts/hand_check.py --quarter 2025Q2 555929 05A027 056055 555642 555516

# The four signals -> docs/analysis/signals-CA.md and signals.csv
uv run nhindex signals            # also stores the tables in the database
uv run nhindex signals --no-save  # while the database is open in the DuckDB view

# Stress-test the rural vs urban findings -> docs/analysis/rural-agency-check-CA.md
uv run python scripts/rural_agency_check.py   # after `nhindex signals` has saved its tables

# The website -> site/ (local; nothing is published)
uv run python scripts/build_site.py    # after `nhindex signals` has saved its tables
uv run python scripts/check_site.py    # recalculates every number on the site from the database
open site/index.html
```

## Browsing the data

`uv run nhindex load` builds one DuckDB database file, `data/nhindex.duckdb`.
It is not in git (the `data/` folder is ignored), so run the steps above to
create it.

| Table | One row is | What it holds |
|---|---|---|
| `pbj_daily` | one nursing home on one day | Cleaned PBJ data with nurse-hour totals and flags. Start here. |
| `raw_pbj_daily` | one nursing home on one day | PBJ data exactly as downloaded, all as text |
| `provider_info` | one nursing home | CMS Provider Information, all as text |
| `ltccc_nurse` | one nursing home in one quarter | LTCCC's figures, used only for validation |
| `state_fips` | one state | State abbreviation to 2-digit FIPS code |
| `county_rucc` | one county | USDA rural-urban code, and whether the county counts as rural |
| `home_quarter_signals` | one nursing home in one quarter | The sums behind the signals, and whether the NH-quarter was included |
| `signals` | one county, group or state in one quarter | The four signals (saved by `uv run nhindex signals`) |

Every column is defined in the [data dictionary](docs/data_dictionary.md).

To browse the tables in your web browser with DuckDB's built-in view:

```bash
uv run python -c "import duckdb; c = duckdb.connect(); c.execute(\"ATTACH 'data/nhindex.duckdb' AS nhindex (READ_ONLY)\"); c.execute('USE nhindex'); c.execute('CALL start_ui()'); input('DuckDB UI at http://localhost:4213. Press Enter to stop.')"
```

Then open <http://localhost:4213>. The tables are under `nhindex` in the
left panel.

- The database is attached read-only, so nothing can be changed by accident.
  (Opening it with `read_only=True` directly does not work: the view then
  cannot save its own settings and shows an "Initialization error".)
- The first run downloads DuckDB's UI add-on, so it needs internet access.
- Close the view before running `uv run nhindex load` again: the database
  cannot be rebuilt while it is open.

Other options: install the DuckDB command-line tool (`brew install duckdb`,
then `duckdb -ui data/nhindex.duckdb`), or the free DBeaver app
(`brew install --cask dbeaver-community`) for a spreadsheet-style view.

A few queries to start with:

```sql
-- one nursing home's quarter, day by day
SELECT work_date, census, nurse_with_admin_hours, nurse_hands_on_hours, flag_reasons
FROM pbj_daily WHERE provnum = '555069' AND quarter = '2026Q2' ORDER BY work_date;

-- nursing homes per county
SELECT county_name, county_fips5, count(DISTINCT provnum) AS nursing_homes
FROM pbj_daily WHERE quarter = '2026Q2' GROUP BY ALL ORDER BY nursing_homes DESC;

-- the four signals by county, latest quarter
SELECT geo_name, nursing_homes, weekend_drop, agency_share, bad_day_share, hprd_trend
FROM signals WHERE variant = 'main' AND level = 'county' AND quarter = '2026Q2' AND shown
ORDER BY weekend_drop DESC;

-- days flagged as unusual
SELECT provname, work_date, census, nurse_with_admin_hours, flag_reasons
FROM pbj_daily WHERE flag_any ORDER BY work_date;
```

## How to cite

Oturkar, A. (2026). *Nursing Home Staffing Index: California, Version 1.* Data: CMS Payroll
Based Journal, July–September 2024 to April–June 2026.
https://adityaoturkar.github.io/Nursing-Home-Staffing-Index/.
https://doi.org/10.5281/zenodo.25776429

The same citation is in [CITATION.cff](CITATION.cff), which GitHub shows as "Cite this repository".

## Disclosure

I join Clipboard Health, a healthcare staffing company, on January 11, 2027. I built this
project independently, on my own time, using public data, and finished version 1 in
December 2026. Clipboard Health did not fund, review or approve it.

## License

| What | License | File |
|---|---|---|
| Code: everything in `src/`, `scripts/` and `tests/`, and the website's style sheet and scripts | MIT | [LICENSE](LICENSE) |
| Results and writing: the results CSV files (`docs/analysis/signals.csv`, `site/downloads/`), the charts (`docs/analysis/charts/`), the website's text, and the reports in `docs/` | CC BY 4.0 | [LICENSE-DATA](LICENSE-DATA) |

**How to credit me:** "Aditya Oturkar, Nursing Home Staffing Index: California, Version 1
(2026), licensed under CC BY 4.0." Add a link to the index, and say if you changed anything.

**Data that is not mine:** the original data come from the Centers for Medicare & Medicaid
Services (Payroll Based Journal and Provider Information) and the US Department of
Agriculture (Rural-Urban Continuum Codes). The validation files also contain figures
published by the Long Term Care Community Coalition (LTCCC). None of these are my work,
and my licenses do not cover them: use them under their publishers' own terms.

## Next steps

- [ ] Approve the headline finding and its wording
- [ ] Publish the California site: the signals by county, the method and the validation page
- [ ] Add the other states (planned for February 2027)
