# Do my numbers match? California, Q2 2026 (April–June 2026)

*Checked December 30, 2026. Part of the Nursing Home Staffing Index.*

Before I publish anything about nursing home staffing, I check my numbers
against other groups that analyze the same federal data. If two independent
teams start from the same raw files and get the same answers, readers can
trust that the data was downloaded and added up correctly.

**Every one of the 1,146 California nursing homes matches LTCCC exactly.** My state totals also match every published figure I checked.

## What I compared

- **My numbers** come from the Centers for Medicare & Medicaid Services
  (CMS) Payroll Based Journal (PBJ): the hours that nursing staff are paid to
  work each day at every nursing home, which nursing homes must report to CMS.
- **LTCCC's numbers** come from the Long Term Care Community Coalition, a
  nonprofit advocacy group that publishes the same PBJ data, nursing home by nursing home,
  each quarter on [nursinghome411.org](https://nursinghome411.org/data/staffing/q2-2026/).

Both use the same definition of **total nurse staffing**: registered nurses
(RNs, including the director of nursing and RNs with admin duties), licensed
practical nurses (LPNs, including those with admin duties), certified nurse
aides, aides in training and medication aides.

Every rate is **total hours divided by total resident days**. I never
average the averages, because that would let a 20-bed nursing home count as much as a
200-bed nursing home.

## 1. State totals against published figures

8 of 8 published figures match my numbers once mine are
rounded the same way.

| Measure | My number | Published | Difference | Source | Result |
|---|---|---|---|---|---|
| Nursing homes reporting | 1,146 | 1,146 | 0 | LTCCC, NursingHomeClear | Matches |
| Average residents per day | 101,137.9 | about 101,138 | -0.1 | LTCCC | Matches |
| Total nurse hours per resident day | 4.3885 | 4.39 | -0.0015 | LTCCC, NursingHomeClear | Matches |
| Registered nurse hours per resident day | 0.5975 | 0.60 | -0.0025 | LTCCC, NursingHomeClear | Matches |
| Weekday nurse hours per resident day | 4.5525 | 4.55 | +0.0025 | NursingHomeClear | Matches |
| Weekend nurse hours per resident day | 3.9778 | 3.98 | -0.0022 | NursingHomeClear | Matches |
| Weekend drop | 12.62% | 13% | -0.38 points | NursingHomeClear | Matches |
| Agency (contract) share of nurse hours | 2.203% | 2.2% | +0.003 points | NursingHomeClear | Matches |

"Matches" means my number, rounded to the same number of decimals as the
published figure, is the same. The weekday, weekend and agency figures are
from NursingHomeClear; I do not have its nursing-home-level data, so those are
checked at state level only. I count Saturday and Sunday as the weekend.

## 2. State totals against LTCCC's file

Here LTCCC's state totals are rebuilt from its own nursing-home-level file, in the
same way its spreadsheet does it.

| Measure | My number | LTCCC file | Difference |
|---|---|---|---|
| Nursing homes | 1,146 | 1,146 | 0 |
| Average residents per day | 101,137.9 | 101,137.9 | 0 |
| Total nurse hours per resident day | 4.3885 | 4.3885 | 0 |
| RN hours per resident day | 0.5975 | 0.5975 | 0 |
| Hands-on nurse hours per resident day | 4.1156 | 4.1156 | 0 |
| Agency (contract) share | 2.203% | 2.203% | 0 |

## 3. By nursing home

I matched every nursing home in the two sources on its CMS facility ID.

- Nursing homes in my data: **1,146**
- Nursing homes in LTCCC's file: **1,146**
- Matched on facility ID: **1,146**
  (only in mine: 0, only in LTCCC's: 0)

| Measure | Nursing homes compared | Nursing homes with any difference | Largest difference |
|---|---|---|---|
| Average residents per day | 1,146 | 0 | 0 |
| Total nurse hours per day | 1,146 | 0 | < 0.000000001 |
| Total nurse hours per resident day | 1,146 | 0 | < 0.000000001 |
| RN hours per resident day | 1,146 | 0 | < 0.000000001 |
| Hands-on nurse hours per resident day | 1,146 | 0 | < 0.000000001 |
| Contract (agency) share of nurse hours | 1,146 | 0 | < 0.000000001 |

A difference smaller than about 0.000000001 is not a real difference. It is
the last-digit rounding every computer makes when it adds up millions of
decimal numbers, and it changes in the 12th decimal place or later.

## 4. What could cause differences, and why I saw none

Differences between two analyses of PBJ data usually come from one of these:

1. **Different data releases.** CMS sometimes republishes a quarter with
   corrections. Because every nursing home matches, my download and LTCCC's file
   must come from the same release.
2. **Different job categories.** For example, leaving out the director of
   nursing, or adding non-nurse staff. Both use the same eight categories.
3. **Different resident counts.** For example, dividing by days reported
   instead of calendar days. Both divide the quarter's totals by the
   91 calendar days.
4. **Facility IDs damaged in a spreadsheet.** CMS facility IDs are six
   characters, and 23 California nursing homes have a letter in theirs (such as
   `05A364`). If IDs are treated as numbers, leading zeros are lost and those
   nursing homes no longer match. I keep IDs as text, and all 1,146 matched.
5. **Removing unusual values.** I flag unusual days (for example, more than
   12 nurse hours per resident) but never delete them. My totals include
   those days and still match LTCCC's, so LTCCC's figures include them too.

I did not adjust any of my numbers to make them match.

## Sources

- CMS, Payroll Based Journal Daily Nurse Staffing, Q2 2026 (April–June 2026),
  [data.cms.gov](https://data.cms.gov/quality-of-care/payroll-based-journal-daily-nurse-staffing).
- LTCCC, Nursing Home Staffing Q2 2026,
  file `PBJ-Nurse-Q2-2026.xlsx` (SHA-256 `002b0ae033d50335…`).
- Nursing-home-level comparison for all 1,146 nursing homes: saved as
  `data/validation/ltccc-CA-2026Q2.csv` when the check runs. It is not part of this repository.
