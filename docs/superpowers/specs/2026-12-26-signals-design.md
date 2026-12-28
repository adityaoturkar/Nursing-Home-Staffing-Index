# Design: the four staffing-strain signals (California v1)

*December 26, 2026. Status: rules approved by the user; signals calculated as a preview (`docs/analysis/signals-CA.md`).*

**Why.** Researchers, reporters and policy makers should be able to cite and use the index, which gives independently verifiable evidence of impact. So launch California soon, keep every figure checkable, and never publish a number without its nursing home count.

**Goals.** Four signals per county, for the state and for rural and urban counties: weekend drop (the lead signal), agency use, bad days and HPRD trend. They are shown side by side. Counties are ranked on weekend drop and agency use only; bad days and HPRD trend are supporting signals, shown as values without county ranks. **Non-goals:** a combined score (maybe later, after outside review) and other states (February 2027). **Anti-goal:** a figure that looks precise but rests on too few nursing homes or on missing days.

**Approaches.** (1) Weekend drop only. (2) All four side by side. (3) All four plus a combined score. **Chosen: 2**, because the new signals are what makes the index citable, and a combined score's weights would be the first thing reviewers attack.

## Rules decided by the user

- Every signal uses **hands-on hours** (`nurse_hands_on_hours`); aides in training count.
- **Unreported days** (residents but zero nurse hours) are left out. An NH-quarter missing **more than 10%** of its days is **left out of all four signals**; how many were left out is shown, by county.
- **Ratios:** add up hours and resident days first, then divide. Never average averages.
- **HPRD trend:** same quarter a year earlier, **only nursing homes present in both**. 2025Q4 is marked **incomplete**.
- **Rural vs urban** difference is shown. The **number of nursing homes** is always shown.

## Signals, per county and quarter (my calls are marked *)

| Signal | Definition |
|---|---|
| HPRD trend | % change in hands-on HPRD vs the same quarter a year earlier, over nursing homes present in both |
| Weekend drop | `1 − weekend HPRD / weekday HPRD` (weekend = Saturday and Sunday) |
| Agency use | `hands-on contract hours / hands-on hours` |
| Bad days | Share of counted days below 80% of the nursing home's average HPRD over **all** its counted days in the quarter (the published rule). A version with separate weekday and weekend averages is kept as a side check only |

- *Rural = USDA Rural-Urban Continuum Codes 2023, codes 4–9 (nonmetro); urban = 1–3.*
- *County and group figures pool the nursing homes: bad days = bad NH-days ÷ all counted NH-days. Every loaded quarter is calculated; the site leads with the latest.*
- Counties with fewer than 3 nursing homes: county signals hidden and the nursing home count shown. Their nursing homes still count in the state and rural/urban figures (approved).
- **Checks, not removals:** likely partly reported days (under 50% of the nursing home's own average) are counted, and so is how many sit next to an unreported day; county results are shown with and without them. Bad days are also shown without nursing homes averaging under 20 residents.
- Output: `nhindex signals` builds the tables `signals` (county and state rows, every variant) and `home_quarter_signals`, plus `docs/analysis/signals-CA.md` and `signals.csv`. *Rural/urban rows are added once the USDA codes are loaded.*

## Before building

- LTCCC check for Q2 2025, the same way as Q2 2026 (needs LTCCC's Q2 2025 file).
- Hand check of 5 nursing homes' daily rows: `docs/validation/hand-check-CA-2025Q2.xlsx` (approved).

## Left to the builder

Code layout, test fixtures, CSV column order.
