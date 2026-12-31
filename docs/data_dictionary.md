# Data dictionary

This file defines every field in the Nursing Home Staffing Index database (`data/nhindex.duckdb`) and in the validation files.

- **Fields that come from CMS** carry CMS's own definition, quoted word for word from the official data dictionaries listed under [Sources](#sources).
- **Fields this project calculates** are defined by the exact rule used in the code (`src/nhindex/db.py`, `src/nhindex/signals.py` and `src/nhindex/validate.py`).

The database has these tables:

| Table | What it holds | One row is |
|---|---|---|
| `raw_pbj_daily` | The PBJ Daily Nurse Staffing files exactly as downloaded, every value kept as text | one nursing home on one day |
| `pbj_daily` | The same rows with proper types, plus calculated totals and flags | one nursing home on one day |
| `provider_info` | CMS Provider Information, every value kept as text | one nursing home |
| `state_fips` | A lookup from state abbreviation to its 2-digit FIPS code | one state |
| `ltccc_nurse` | LTCCC's published facility figures, used only to check my numbers | one nursing home in one quarter |
| `county_rucc` | USDA Rural-Urban Continuum Codes 2023, every US county | one county |
| `signals` | The four signals for counties, rural and urban groups and the state, for every variant | one area in one quarter, per variant |
| `home_quarter_signals` | Each nursing home's sums behind the signals, and whether it was included | one nursing home in one quarter, per variant |

Only the states set in `nhindex.toml` are loaded (California in version 1).

---

## 1. PBJ Daily Nurse Staffing (CMS fields)

Source: *Payroll Based Journal Daily Nurse Staffing Data Dictionary 2022*, CMS. Definitions are quoted exactly. In `pbj_daily` each column has the same name in lower case (for example `Hrs_RN` becomes `hrs_rn`); a few are renamed, as shown in the right-hand column.

### Identifiers, place and date

| CMS column | CMS definition | In `pbj_daily` | My notes |
|---|---|---|---|
| `PROVNUM` | Medicare provider number | `provnum` (text) | Kept as text so leading zeros survive (for example `055001`). CMS's Nursing Home Data Dictionary says the CCN "always has 6 characters, and these can be letters or numbers". |
| `PROVNAME` | Provider name | `provname` | Shown as published (upper case). |
| `CITY` | Provider City | `city` | |
| `STATE` | Postal abbreviation for State | `state` | The only filter applied when loading. |
| `COUNTY_NAME` | Name of Provider County, unique within state | `county_name` | |
| `COUNTY_FIPS` | FIPS Code for Provider County, unique within state | `county_fips3` | Padded to 3 digits. See `county_fips5` below. |
| `CY_Qtr` | Calendar Quarter (yyyyQq, e.g. 2018Q4) | `quarter` | |
| `WorkDate` | Day for Reported Hours (yyyymmdd) | `work_date` (date) | |
| `MDScensus` | Resident Census from MDS | `census` (whole number) | The number of residents that day, worked out by CMS from the Minimum Data Set (MDS) resident assessments, not reported by the nursing home. |

### Hours worked

Each staff category has three columns:

- the **total** (`Hrs_X`),
- the hours worked by the nursing home's own **employees** (`Hrs_X_emp`),
- the hours worked by **contract** (agency) staff (`Hrs_X_ctr`).

Total = employee + contract. All hours are the hours staff were paid to work that day.

| CMS column | CMS definition | My group |
|---|---|---|
| `Hrs_RNDON` | Total Hours for RN Director of Nursing | RN, admin |
| `Hrs_RNDON_emp` | Employee Hours for RN Director of Nursing | |
| `Hrs_RNDON_ctr` | Contract Hours for RN Director of Nursing | |
| `Hrs_RNadmin` | Hours for RN with administrative duties | RN, admin |
| `Hrs_RNadmin_emp` | Employee Hours for RN with administrative duties | |
| `Hrs_RNadmin_ctr` | Contract Hours for RN with administrative duties | |
| `Hrs_RN` | Total Hours for RN | RN, hands-on |
| `Hrs_RN_emp` | Employee Hours for RN | |
| `Hrs_RN_ctr` | Contract Hours for RN | |
| `Hrs_LPNadmin` | Total Hours for LPN w/ admin duties | LPN, admin |
| `Hrs_LPNadmin_emp` | Employee Hours for LPN w/ admin duties | |
| `Hrs_LPNadmin_ctr` | Contract Hours for LPN w/ admin duties | |
| `Hrs_LPN` | Total Hours for LPN | LPN, hands-on |
| `Hrs_LPN_emp` | Employee Hours for LPN | |
| `Hrs_LPN_ctr` | Contract Hours for LPN | |
| `Hrs_CNA` | Total Hours for CNA | Aide, hands-on |
| `Hrs_CNA_emp` | Employee Hours for CNA | |
| `Hrs_CNA_ctr` | Contract Hours for CNA | |
| `Hrs_NAtrn` | Total Hours for Nurse aide in training | Aide, hands-on |
| `Hrs_NAtrn_emp` | Employee Hours for Nurse aide in training | |
| `Hrs_NAtrn_ctr` | Contract Hours for Nurse aide in training | |
| `Hrs_MedAide` | Total Hours for Med Aide/Technician | Aide, hands-on |
| `Hrs_MedAide_emp` | Employee Hours for Med Aide/Technician | |
| `Hrs_MedAide_ctr` | Contract Hours for Med Aide/Technician | |

Abbreviations: **RN** registered nurse; **LPN** licensed practical nurse; **CNA** certified nurse aide; **DON** director of nursing.

The CMS dictionary also lists a field `incomplete` ("(0/1) Provider has incomplete staffing data"). It is not in the quarterly files I download, so it is not in my database.

---

## 2. Calculated fields in `pbj_daily`

All of these are worked out for **one nursing home on one day**.

### Place and file

| Field | Definition |
|---|---|
| `county_fips5` | The standard 5-digit county code: the state's 2-digit FIPS code (from `state_fips`) followed by `COUNTY_FIPS` padded to 3 digits. Example: California `06` + Los Angeles `037` = `06037`. Counties are compared on this code. |
| `county_fips3` | `COUNTY_FIPS` padded to 3 digits with leading zeros. |
| `source_quarter` | The quarter in the name of the file the row came from (for example `2026Q2` from `pbj_nurse_CA_2026Q2.csv`). Used to check that each row sits in the right file. |

### Nurse-hour totals

These add up **total** columns (`Hrs_X`) only. Adding the `_emp` and `_ctr` columns as well would count every hour twice.

The names follow one pattern, `<role>_<scope>_hours`:

- **`with_admin`** includes the director of nursing (DON) and admin nurses.
- **`hands_on`** leaves them out, keeping only the nurses giving direct care.

Aides have no admin category, so they only have a `hands_on` column.

| Field | Definition | Formula |
|---|---|---|
| `rn_with_admin_hours` | All registered-nurse hours, including the DON and RN admin | `Hrs_RNDON + Hrs_RNadmin + Hrs_RN` |
| `rn_hands_on_hours` | RN hours without the DON and RN admin | `Hrs_RN` |
| `lpn_with_admin_hours` | All licensed-practical-nurse hours, including LPN admin | `Hrs_LPNadmin + Hrs_LPN` |
| `lpn_hands_on_hours` | LPN hours without LPN admin | `Hrs_LPN` |
| `aide_hands_on_hours` | All aide hours (aides have no admin category) | `Hrs_CNA + Hrs_NAtrn + Hrs_MedAide` |
| `nurse_with_admin_hours` | **Total nurse hours.** All 8 nursing categories, the same set CMS adds up for "total nurse staffing" on Care Compare | `rn_with_admin_hours + lpn_with_admin_hours + aide_hands_on_hours` |
| `nurse_hands_on_hours` | **Hands-on nurse hours.** Total nurse hours without the DON and admin nurses (LTCCC calls this "nurse care staff") | `rn_hands_on_hours + lpn_hands_on_hours + aide_hands_on_hours` |
| `nurse_admin_hours` | Hours of nurses in management roles, who mostly work weekdays and give little direct care | `Hrs_RNDON + Hrs_RNadmin + Hrs_LPNadmin`, which equals `nurse_with_admin_hours − nurse_hands_on_hours` |
| `nurse_with_admin_hours_ctr` | Contract (agency) hours across all 8 categories | sum of the 8 `Hrs_X_ctr` columns |
| `nurse_hands_on_hours_ctr` | Contract hours across the 5 hands-on categories | `Hrs_RN_ctr + Hrs_LPN_ctr + Hrs_CNA_ctr + Hrs_NAtrn_ctr + Hrs_MedAide_ctr` |

Open question: aides in training (`Hrs_NAtrn`) are counted as hands-on, following CMS and LTCCC. This has not been confirmed for the index yet.

### Flags

Flags mark unusual days. **No row is ever deleted or changed because of a flag.** Each flag is true or false. Where a flag divides by census, that is hours per resident day (HPRD) for that one day.

The HPRD limits come from the limits CMS uses to leave out extreme values from its staffing ratings. CMS applies them to a whole quarter; I apply them to each day, and only to mark the day.

| Field | True when | Why it matters |
|---|---|---|
| `flag_census_zero` | `census` is missing or 0 | No residents means no per-resident figure is possible |
| `flag_no_nurse_hours` | `census > 0` and `nurse_with_admin_hours = 0` | Residents but no nurse hours: usually a day the nursing home did not report (CMS appears to fill those days with zeros) |
| `flag_hprd_high` | `census > 0` and `nurse_with_admin_hours / census > 12` | More than 12 nurse hours per resident: likely a reporting error |
| `flag_hprd_low` | `nurse_with_admin_hours > 0` and `nurse_with_admin_hours / census < 1.5` | Fewer than 1.5 nurse hours per resident: likely a reporting error or very low staffing |
| `flag_aide_hprd_high` | `census > 0` and `aide_hands_on_hours / census > 5.25` | More than 5.25 aide hours per resident: likely a reporting error |
| `flag_negative_hours` | Any of the 24 hour columns is below 0 | Hours cannot be negative |
| `flag_parts_mismatch` | For any category, total differs from employee + contract by more than 0.01 hours | The three columns disagree |
| `flag_bad_value` | `census`, `work_date` or any hour column is missing or could not be read as a number or date | The raw value was blank or malformed |
| `flag_any` | Any of the flags above is true | |
| `flag_reasons` | A list of the flags that are true, without the `flag_` prefix (for example `['hprd_low']`) | Easier to read than eight true/false columns |

---

## 3. Measures (calculated per nursing home, county or state)

These are defined in `src/nhindex/validate.py` and used in the LTCCC validation. The same definitions will be used for the index.

**The rule for every ratio: add up all the hours, then divide by the total of all resident days. Never average the nursing homes' averages.** This way a nursing home with 200 residents counts ten times as much as a nursing home with 20, which reflects how many residents get that level of care.

A **resident day** is one resident on one day. A nursing home's resident days for a quarter = the sum of `census` over the quarter's days.

| Measure | Definition | Formula |
|---|---|---|
| Nursing homes | Nursing homes with at least one PBJ row in the quarter | `count(DISTINCT provnum)` |
| Average residents per day | Resident days divided by the number of days | per nursing home: `sum(census) / calendar days in the quarter`; per state: `sum(census) / days with data` |
| Average nurse hours per day (nursing home) | Total nurse hours divided by calendar days in the quarter | `sum(nurse_with_admin_hours) / calendar days` |
| Total nurse HPRD | Total nurse hours per resident day | `sum(nurse_with_admin_hours) / sum(census)` |
| RN HPRD | Registered-nurse hours per resident day, DON and RN admin included | `sum(rn_with_admin_hours) / sum(census)` |
| Hands-on HPRD | Hands-on nurse hours per resident day (LTCCC: "care staff HPRD") | `sum(nurse_hands_on_hours) / sum(census)` |
| Weekday HPRD | Total nurse HPRD on Monday–Friday only | `sum(nurse_with_admin_hours) / sum(census)`, weekdays only |
| Weekend HPRD | Total nurse HPRD on Saturday and Sunday only | `sum(nurse_with_admin_hours) / sum(census)`, weekends only |
| Weekend drop | How much lower weekend staffing is than weekday staffing, as a share of weekday staffing | `1 − weekend HPRD / weekday HPRD` |
| Agency share | Share of nurse hours worked by contract (agency) staff | `sum(nurse_with_admin_hours_ctr) / sum(nurse_with_admin_hours)` |

Calendar days in a quarter are 90, 91 or 92 (91 for Q2). LTCCC divides by these too, which is why my per-nursing-home figures match theirs.

### The four signals (`signals` table)

All four use **hands-on hours** (`nurse_hands_on_hours`). Rules decided 2026-12-26; they are listed on the site's Method page (`site/method.html#rules`).

- **Counted day:** a day with residents (`census > 0`) and nurse hours. A day with residents but zero nurse hours is *unreported* and left out.
- **Left out:** an NH-quarter whose counted days are fewer than 90% of the quarter's calendar days is left out of all four signals.
- **Likely partly reported day:** a counted day below 50% of the nursing home's own HPRD for the quarter. Kept in the main figures; the `without_partial_days` variant drops them.

| Field | Definition |
|---|---|
| `variant` | `main`: the published rules. `without_partial_days`: partly reported days dropped. `bad_days_split`: bad days judged against separate weekday and weekend averages (side check). `bad_days_20plus_residents`: nursing homes averaging under 20 residents left out of bad days only |
| `level` | `county`, `rural_urban` or `state` |
| `geo_id`, `geo_name` | 5-digit county code and county name; `rural` / `urban`; or the state code |
| `incomplete_quarter` | True for 2025Q4, when about 90 California nursing homes are missing from the CMS file |
| `counties` | Counties with at least one nursing home in the row |
| `nursing_homes_reporting` | Nursing homes with at least one PBJ row in the quarter |
| `nursing_homes_left_out` | Of those, NH-quarters left out for missing more than 10% of days |
| `nursing_homes` | Nursing homes included in the signals (`nursing_homes_reporting − nursing_homes_left_out`) |
| `hands_on_hprd` | `sum(hands-on hours) / sum(residents)` over counted days of included nursing homes |
| `weekday_hprd`, `weekend_hprd` | The same, Monday–Friday or Saturday–Sunday only |
| `weekend_drop` | **Weekend drop** (lead signal): `1 − weekend_hprd / weekday_hprd` |
| `weekday_hprd_all_staff`, `weekend_hprd_all_staff` | The same with all nurse staff (`nurse_with_admin_hours`), for comparison only |
| `weekend_drop_all_staff` | Weekend drop with all nurse staff, including the director of nursing and admin nurses. For comparison only: shows how much of the drop is admin staff |
| `agency_share` | **Agency use:** `sum(nurse_hands_on_hours_ctr) / sum(nurse_hands_on_hours)` |
| `bad_day_share` | **Bad days** (supporting, not ranked): counted days below 80% of the nursing home's own HPRD over all its counted days in the quarter, as a share of all counted NH-days |
| `bad_day_nursing_homes` | Nursing homes in the bad-days figure |
| `hprd_trend` | **HPRD trend** (supporting, not ranked): `(HPRD this quarter / HPRD same quarter a year earlier) − 1`, over nursing homes included in both quarters only |
| `hprd_trend_nursing_homes` | Nursing homes in the HPRD trend figure |
| `shown` | False for counties with fewer than 3 included nursing homes; their nursing homes still count in the rural/urban and state rows |

Rural and urban come from `county_rucc`: **rural** = codes 4–9 (nonmetro), **urban** = codes 1–3 (metro).

`home_quarter_signals` holds each NH-quarter's sums behind these figures, plus `included` and `left_out_reason`: the main reason an NH-quarter was left out (`unreported days`, `days with no residents`, or `days missing from the CMS file`).

---

## 4. `state_fips` (lookup)

| Field | Definition |
|---|---|
| `state` | Two-letter postal abbreviation (50 states, DC, PR, GU, VI) |
| `state_fips` | The state's 2-digit FIPS code (for example `CA` → `06`), from the US Census Bureau's standard codes |

---

## 5. Provider Information (CMS fields)

Source: *Nursing Home Care Compare and Provider Data Catalog Consolidated Data Dictionary*, CMS, updated November 2026, Table 2. Definitions are quoted exactly.

The `provider_info` table keeps every column of the CMS file, as text, under its original column name, plus one added column, `provnum`. The pipeline currently uses Provider Information only to check that PBJ nursing homes match CMS's list of active nursing homes. The table below covers the columns I use or will use for cross-checks; the CMS dictionary (Table 2) defines all the others.

| Column | CMS definition | CMS type | My notes |
|---|---|---|---|
| `provnum` | (added by me) | | A copy of `CMS Certification Number (CCN)`, named to match PBJ for joining |
| `CMS Certification Number (CCN)` | CMS Certification Number (CCN) | Text (6) | Same identifier as PBJ's `PROVNUM` |
| `Provider Name` | Provider Name | Text | |
| `City/Town` | Provider City/Town | Text | |
| `State` | Provider State – postal abbreviation | Text (2) | The only filter applied when loading |
| `ZIP Code` | Provider Zip Code | Numeric | |
| `Provider SSA County Code` | SSA county code | Numeric | A Social Security Administration code, **not** a FIPS code. I use the PBJ county FIPS instead. |
| `County/Parish` | Provider County/Parish Name | Text | |
| `Urban` | Urban/Rural flag: Y=Urban; N=Rural. Urban is defined by a non-missing CBSA (core-based statistical area) code or a MSA (metropolitan statistical area) code > 0. | Y/N | |
| `Ownership Type` | Nature of organization that operates a provider of services | Text | |
| `Number of Certified Beds` | Number of Federally Certified Beds | Numeric | |
| `Average Number of Residents per Day` | Average number of residents based on MDS daily census | Numeric | |
| `Chain Name` | Unique name identifying a group of nursing homes that share at least one individual or organizational owner, officer, or entity with operational/managerial control | Text | |
| `Chain ID` | Unique numeric identifier assigned to each chain | Numeric | |
| `Staffing Rating` | Staffing Rating (1-5) | Numeric | |
| `Reported Nurse Aide Staffing Hours per Resident per Day` | Reported Nurse Aide Staffing - Hours per Resident per Day | Numeric | |
| `Reported LPN Staffing Hours per Resident per Day` | Reported LPN Staffing - Hours per Resident per Day | Numeric | |
| `Reported RN Staffing Hours per Resident per Day` | Reported RN Staffing - Hours per Resident per Day | Numeric | |
| `Reported Licensed Staffing Hours per Resident per Day` | Reported Licensed Staffing - Hours per Resident per Day (RN + LPN) | Numeric | |
| `Reported Total Nurse Staffing Hours per Resident per Day` | Reported Total Nurse Staffing - Hours per Resident per Day (Aide+LPN+RN) | Numeric | CMS's own version of my total nurse HPRD |
| `Total number of nurse staff hours per resident per day on the weekend` | Total number of nurse staff hours on the weekend - Hours per resident per day | Numeric | CMS's own version of my weekend HPRD |
| `Registered Nurse hours per resident per day on the weekend` | Registered Nurse hours on the weekend - Hours per resident per day | Numeric | |
| `Total nursing staff turnover` | Total nursing staff turnover | Numeric | |
| `Registered Nurse turnover` | Registered Nurse turnover | Numeric | |
| `Latitude` | Latitude of facility address | Numeric | |
| `Longitude` | Longitude of facility address | Numeric | |
| `Processing Date` | Date the data was retrieved | Date | |

Note: CMS calculates the "Reported" staffing figures with its own rules. They may be for a different quarter from the one being compared, and CMS leaves blank the figures of nursing homes whose data fail its checks (the footnote columns say why). Use them for rough comparison, not exact matching.

---

## 6. `ltccc_nurse` (validation only)

Facility figures published by the Long Term Care Community Coalition (LTCCC), read from the "Nurse" sheet of `PBJ-Nurse-Q2-2026.xlsx`. They are used only to check my numbers and never feed the index. The definitions are LTCCC's column headers; LTCCC works out each figure from the same CMS PBJ data.

| Field | LTCCC column | Definition |
|---|---|---|
| `quarter` | (added by me) | The quarter the file covers, for example `2026Q2` |
| `provnum` | `PROVNUM` | CMS Certification Number. If Excel stored it as a number, I pad it back to 6 digits |
| `provnum_was_number` | (added by me) | True if the ID had been stored as a number and was padded |
| `state` | `State` | State abbreviation |
| `provname` | `PROVNAME` | Provider name |
| `census` | `MDScensus` | Average residents per day over the quarter's calendar days |
| `total_hours` | `Total Nurse Staff Hours` | Average total nurse hours per day |
| `care_hours` | `Total Nurse Care Staff Hours (excl. Admin/DON)` | Average hands-on nurse hours per day |
| `rn_with_admin_hours` | `Total RN Hours (w/ Admin, DON)` | Average RN hours per day, DON and admin included |
| `contract_hours` | `Total Contract Hours` | Average contract (agency) nurse hours per day |
| `total_hprd` | `Total Nurse Staff HPRD` | Total nurse hours per resident day |
| `rn_hprd` | `Total RN Staff HPRD` | RN hours per resident day |
| `care_hprd` | `Total Nurse Care Staff HPRD (excl. Admin/DON)` | Hands-on nurse hours per resident day |
| `contract_share` | `% Total Nurse Contract` | Contract share of total nurse hours |

### Validation file `data/validation/ltccc-CA-<quarter>.csv`

Written by `nhindex validate`; not part of this repository. One row per nursing home. For each measure there are three columns: `ours_<measure>`, `ltccc_<measure>` and `diff_<measure>` (= mine − LTCCC). The measures are `census`, `total_hours`, `total_hprd`, `rn_hprd`, `care_hprd` and `contract_share`, defined as in section 3. `flagged_days` is the number of the nursing home's days with `flag_any` true.

---

## 7. `county_rucc` (USDA rural codes)

Source: USDA Economic Research Service, *Rural-Urban Continuum Codes 2023*. Columns are renamed from USDA's long-format file (one row per county and attribute).

| Field | USDA attribute | Definition |
|---|---|---|
| `county_fips5` | `FIPS` | 5-digit county FIPS code |
| `state`, `county_name` | `State`, `County_Name` | State abbreviation and county name |
| `rucc_2023` | `RUCC_2023` | Rural-Urban Continuum Code, 1 (metro, 1 million people or more) to 9 (nonmetro, under 5,000 urban population, not next to a metro area) |
| `rucc_description` | `Description` | USDA's description of the code |
| `population_2020` | `Population_2020` | 2020 Census population |
| `rural` | (added by me) | True for codes 4–9 (nonmetro) |

---

## Sources

- CMS, *Payroll Based Journal Daily Nurse Staffing Data Dictionary 2022* (page last updated 30 October 2024): <https://data.cms.gov/resources/payroll-based-journal-daily-nurse-staffing-data-dictionary-2022>
- CMS, *Payroll Based Journal* dataset: <https://data.cms.gov/quality-of-care/payroll-based-journal-daily-nurse-staffing>. Methodology: <https://data.cms.gov/resources/payroll-based-journal-methodology-0>
- CMS, *Nursing Home Care Compare and Provider Data Catalog Consolidated Data Dictionary*, updated November 2026: <https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/nursing_home/NH_Data_Dictionary.pdf>
- CMS, *Provider Information* dataset: <https://data.cms.gov/provider-data/dataset/4pq5-n9py>
- LTCCC, *Q2 2026 staffing data*: <https://nursinghome411.org/data/staffing/q2-2026/>
- USDA Economic Research Service, *Rural-Urban Continuum Codes 2023*: <https://www.ers.usda.gov/data-products/rural-urban-continuum-codes>
