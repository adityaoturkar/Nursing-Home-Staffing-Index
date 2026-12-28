# How the data pipeline works

Three commands, run from the project folder:

```bash
uv sync                 # install Python packages (DuckDB, pytest)
uv run nhindex download # get the data from CMS        -> data/raw/
uv run nhindex load     # build the database           -> data/nhindex.duckdb
uv run nhindex report   # check the data               -> docs/data_check.md
uv run pytest           # run the tests
```

`data/` is not committed to git. Anyone can rebuild it with the commands above.

## Settings: which states

The states live in one settings file, `nhindex.toml`, not in the code:

```toml
states = ["CA"]   # 2-letter codes, or ["ALL"] for every state and territory
quarters = 8      # how many recent PBJ quarters to use
```

To try other states for one run without editing the file, put `--states`
before the command:

```bash
uv run nhindex --states CA,NV download
uv run nhindex --states CA,NV load
uv run nhindex --states CA,NV report
```

The state filter is the only place a state appears. Everything else works
the same for any state: county codes use each row's own state code, and
every check in the report is broken down by state.

## Step 1: Find the files (`sources.py`)

CMS lists all of its datasets in one catalog. Each quarter of the Payroll
Based Journal (PBJ) Daily Nurse Staffing data is its own entry there. The
code reads the catalog and picks the 8 most recent complete quarters, so it
moves forward on its own when CMS adds a quarter.

Some quarters list two API links: a rolling "latest" link and the quarter's
own link. We use the one that matches the published CSV file, so we always
know exactly which release we have.

## Step 2: Download the configured states (`download.py`)

The national PBJ files are about 240 MB per quarter. Instead of downloading
those, we ask the CMS API for one state's rows at a time, 5,000 rows per
request. Each state and quarter is saved as its own file, for example
`pbj_nurse_CA_2026Q2.csv`. Files already downloaded are skipped, so adding
states later only downloads the new ones.

- **Row count check:** we ask the API how many rows the state has in each
  quarter, and stop with an error if we did not receive exactly that many.
- **State check:** we stop if any row is from a different state.
- **Everything saved as text:** each value is saved exactly as CMS sent it.
  Nothing is converted to a number at this stage. That is how leading zeros
  survive (provider `055001` stays `055001`, not `55001`).
- **Manifest:** `data/raw/manifest.json` records which CMS dataset each file
  came from, when it was downloaded, and a fingerprint (SHA-256) of each file.
  New downloads are added to it; earlier entries are kept.

Provider Information is one small national file (about 9 MB). We save it
whole and keep the configured states in the next step.

## Step 3: Build the database (`db.py`)

The database is a single DuckDB file, `data/nhindex.duckdb`, with these tables:

| Table | What it holds |
|---|---|
| `raw_pbj_daily` | PBJ rows exactly as downloaded, all text |
| `pbj_daily` | The same rows, cleaned and typed (one row per nursing home per day) |
| `provider_info` | Provider Information for the configured states, all text |
| `state_fips` | State abbreviation to 2-digit state code |

The load step uses only the files for the configured states, and only the
most recent quarters. It stops with an error if any state is missing any of
those quarters, so no state is quietly compared over a different period.

What the cleaning step does:

- **PROVNUM stays text.** It is an ID, not a number, so it is never converted.
- **County code.** PBJ gives a 3-digit county code (`037`). We add the row's
  own 2-digit state code in front to get the standard 5-digit county code
  (for example `06` + `037` = `06037`, Los Angeles, California). Short codes
  are padded with zeros first (`37` becomes `037`).
- **Dates and numbers.** The date text (`20260401`) becomes a real date.
  Census and hours become numbers. A value that cannot be read becomes empty
  and is flagged; the row is not dropped.
- **Nurse hours.** We add up RN, LPN and aide hours (see below).
- **Flags.** Each NH-day gets true/false columns for unusual values, a
  `flag_any` column, and a `flag_reasons` list. **No row is deleted.**

### Which columns count as nurse hours, and why

We count the same 8 job categories CMS uses for "total nurse staffing" on
Care Compare:

| Group | Columns |
|---|---|
| Registered nurses (RN) | `Hrs_RNDON` (director of nursing), `Hrs_RNadmin` (RNs with admin duties), `Hrs_RN` |
| Licensed practical nurses (LPN) | `Hrs_LPNadmin`, `Hrs_LPN` |
| Nurse aides | `Hrs_CNA`, `Hrs_NAtrn` (aides in training), `Hrs_MedAide` (medication aides) |

- Each category has three columns: total (`Hrs_RN`), employee (`Hrs_RN_emp`)
  and contract (`Hrs_RN_ctr`). We add the **totals only**. Adding the
  employee and contract columns too would count every hour twice.
- We keep the contract columns separately (`nurse_with_admin_hours_ctr`) for the later
  agency-use signal.

### Two totals: all nurses, and hands-on nurses only

The director of nursing and nurses with admin duties mostly work weekdays and
give little direct care. Counting them makes weekends look worse than they
are, so every NH-day carries both totals:

| Column | What it adds up |
|---|---|
| `nurse_with_admin_hours` | All 8 categories (CMS's "total nurse staffing") |
| `nurse_hands_on_hours` | `Hrs_RN`, `Hrs_LPN`, `Hrs_CNA`, `Hrs_NAtrn`, `Hrs_MedAide` (LTCCC's "nurse care staff") |
| `nurse_admin_hours` | `Hrs_RNDON`, `Hrs_RNadmin`, `Hrs_LPNadmin` |

`nurse_with_admin_hours` = `nurse_hands_on_hours` + `nurse_admin_hours`.
The names follow one pattern: `with_admin` includes the director of nursing and
admin nurses, `hands_on` leaves them out. Each total is also split by role, so
skill mix stays visible: `rn_with_admin_hours` / `rn_hands_on_hours`,
`lpn_with_admin_hours` / `lpn_hands_on_hours`, and `aide_hands_on_hours`
(aides have no admin category). Contract hours exist for both totals:
`nurse_with_admin_hours_ctr` and `nurse_hands_on_hours_ctr`.
- Using CMS's own definition means our numbers can be compared with Care
  Compare and with LTCCC, which uses the same PBJ data.
- Non-nurse staff (therapists, activities, and so on) are in a separate PBJ
  file and are not counted.

### Extreme-value flags

| Flag | Rule |
|---|---|
| `hprd_high` | Total nurse hours per resident per day above 12 |
| `hprd_low` | Total nurse hours per resident per day below 1.5 |
| `aide_hprd_high` | Aide hours per resident per day above 5.25 |
| `census_zero` | No residents recorded that day |
| `no_nurse_hours` | Residents present, but zero nurse hours |
| `negative_hours` | Any hours below zero |
| `parts_mismatch` | A total that does not equal employee + contract |
| `bad_value` | A date, census or hours value that is not readable |

The 12, 1.5 and 5.25 limits are the ones CMS uses to leave out implausible
staffing from its ratings. CMS applies them to a whole quarter; we apply them
to single days, so they catch more. They are settings in `db.py` and easy to
change.

## Step 4: Check the data (`checks.py`)

`nhindex report` writes `docs/data_check.md` with, for each state and quarter:

- number of nursing homes and rows, first and last date
- **missing days:** days in the quarter with no row for a nursing home that did report
- **duplicate days:** more than one row for the same nursing home and date
- **whole-quarter gaps:** nursing homes with no rows in a quarter, even though they
  reported before and after it
- rows dated outside their quarter, or in the wrong quarter's file
- ID checks (6-character PROVNUM, valid county codes, match to Provider Information)
- flag counts, and each nurse column's share of hours

The signals (weekend drop, agency use, bad days, HPRD trend) are calculated separately by `nhindex signals`; see [the signals report](analysis/signals-CA.md).

## Step 5: Check against LTCCC (`validate.py`)

LTCCC (Long Term Care Community Coalition) publishes a home-by-home
spreadsheet each quarter from the same PBJ data. Download it from
[nursinghome411.org](https://nursinghome411.org/data/staffing/) into
`data/external/ltccc/`, then run:

```bash
uv run nhindex validate --quarter 2026Q2 --ltccc-file data/external/ltccc/PBJ-Nurse-Q2-2026.xlsx
```

For each configured state it:

- matches every nursing home on its facility ID (kept as text on both sides)
- compares residents, hours, total, RN and hands-on hours per resident day,
  and contract share, nursing home by nursing home
- compares state totals with published figures kept in
  `validation/targets/<STATE>-<quarter>.toml`, if that file exists
- writes `docs/validation/ltccc-<STATE>-<quarter>.md` and a CSV with every nursing home

It never changes our numbers. Every rate is total hours divided by total
resident days, never an average of averages.
